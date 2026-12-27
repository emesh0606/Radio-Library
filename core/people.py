"""出演者の名寄せを管理する。"""

import sqlite3

from core.performers import Performer
from core.text import to_key


class PeopleRepository:
    """人物と別表記の読み書きを行う。"""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Args:
            connection: DB接続
        """
        self._connection = connection

    def save_appearances(self, recording_id: int, performers: list[Performer]) -> None:
        """1つの録音の出演者を登録し直す。

        Args:
            recording_id: 録音のid
            performers: 書かれていた順の出演者
        """
        self._connection.execute("DELETE FROM appearances WHERE recording_id = ?", (recording_id,))
        for position, performer in enumerate(performers):
            self._ensure_alias(performer)
            self._connection.execute(
                "INSERT INTO appearances (recording_id, position, raw) VALUES (?, ?, ?)",
                (recording_id, position, performer.raw),
            )

    def add_guests(self, recording_id: int, performers: list[Performer]) -> None:
        """手動で入力したゲストを追加する。

        Args:
            recording_id: 録音のid
            performers: 追加するゲスト
        """
        for performer in performers:
            self._ensure_alias(performer)
            self._connection.execute(
                "INSERT OR IGNORE INTO guests (recording_id, raw) VALUES (?, ?)",
                (recording_id, performer.raw),
            )

    def remove_guest(self, recording_id: int, person_id: int) -> None:
        """手動で追加したゲストを取り消す。録音のタグにある出演者は消えない。

        Args:
            recording_id: 録音のid
            person_id: 取り消す人物のid
        """
        self._connection.execute(
            """
            DELETE FROM guests WHERE recording_id = ?
                AND raw IN (SELECT raw FROM aliases WHERE person_id = ?)
            """,
            (recording_id, person_id),
        )

    def list_people(self) -> list[dict]:
        """録音に登場する人物の一覧を返す。

        Returns:
            名前順の人物。別表記と出演本数を含む
        """
        rows = self._connection.execute(
            """
            SELECT p.id, p.name, p.hidden, a.raw, COUNT(DISTINCT r.id) AS count
            FROM people p
            JOIN aliases a ON a.person_id = p.id
            JOIN all_appearances ap ON ap.raw = a.raw
            JOIN recordings r ON r.id = ap.recording_id AND r.file_state = 'ok'
            GROUP BY p.id, a.raw
            ORDER BY p.name, a.raw
            """
        )
        people: dict[int, dict] = {}
        for row in rows:
            person = people.setdefault(
                row["id"],
                {
                    "id": row["id"],
                    "name": row["name"],
                    "hidden": bool(row["hidden"]),
                    "aliases": [],
                },
            )
            person["aliases"].append({"raw": row["raw"], "count": row["count"]})
        return list(people.values())

    def merge(self, target_id: int, source_ids: list[int]) -> None:
        """複数の人物を1人にまとめる。

        元の人物の行は残す。消さなくても、別表記がなければ一覧には出ない。

        Args:
            target_id: 残す人物のid
            source_ids: まとめられる人物のid
        """
        self._connection.executemany(
            "UPDATE aliases SET person_id = ? WHERE person_id = ?",
            [(target_id, source_id) for source_id in source_ids if source_id != target_id],
        )

    def split(self, raw: str) -> None:
        """1つの表記を、別の人物として切り離す。

        Args:
            raw: 切り離す元の表記
        """
        cursor = self._connection.execute("INSERT INTO people (name) VALUES (?)", (raw,))
        self._connection.execute(
            "UPDATE aliases SET person_id = ? WHERE raw = ?", (cursor.lastrowid, raw)
        )

    def update_person(self, person_id: int, name: str, hidden: bool) -> None:
        """表示名と、タグに出すかどうかを変更する。

        Args:
            person_id: 人物のid
            name: 新しい表示名
            hidden: Trueなら、すべての録音でタグに出さない
        """
        self._connection.execute(
            "UPDATE people SET name = ?, hidden = ? WHERE id = ?", (name, int(hidden), person_id)
        )

    def _ensure_alias(self, performer: Performer) -> None:
        """初めて見る表記を、人物に割り当てる。

        登録済みの表記は触らない。手作業の統合・分離を、再スキャンで壊さないため。

        Args:
            performer: 出演者
        """
        known = self._connection.execute(
            "SELECT 1 FROM aliases WHERE raw = ?", (performer.raw,)
        ).fetchone()
        if known:
            return
        person_id = self._find_same_name(performer.match_key)
        if person_id is None:
            person_id = self._connection.execute(
                "INSERT INTO people (name) VALUES (?)", (performer.name,)
            ).lastrowid
        self._connection.execute(
            "INSERT INTO aliases (raw, match_key, person_id) VALUES (?, ?, ?)",
            (performer.raw, performer.match_key, person_id),
        )

    def _find_same_name(self, match_key: str) -> int | None:
        """同じ名前の人物を探す。

        Args:
            match_key: 名前の比較用文字列

        Returns:
            人物のid。いなければNone
        """
        same_alias = self._connection.execute(
            "SELECT person_id FROM aliases WHERE match_key = ? ORDER BY person_id LIMIT 1",
            (match_key,),
        ).fetchone()
        if same_alias:
            return same_alias["person_id"]
        # 名寄せ画面で変えた表示名は別表記に入っていないため、こちらも調べる
        people = self._connection.execute(
            "SELECT id, name FROM people WHERE id IN (SELECT person_id FROM aliases) ORDER BY id"
        )
        return next((row["id"] for row in people if to_key(row["name"]) == match_key), None)

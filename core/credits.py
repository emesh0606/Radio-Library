"""出演者欄の原文と手直しを保存し、そこから録音ごとの出演者を作る。"""

import json
import sqlite3

from core.people import PeopleRepository
from core.performers import (
    Credit,
    collect_known_names,
    split_credits,
    split_names,
    split_typed_names,
    to_performers,
)
from core.text import to_key


class CreditRepository:
    """原文・手直しの読み書きと、出演者の作り直しを行う。"""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Args:
            connection: DB接続
        """
        self._connection = connection

    def save_artists(self, recording_id: int, artists: list[str]) -> None:
        """出演者欄の原文を保存する。

        原文を残しておくと、規則や手直しが変わってもファイルを読み直さずに済む。

        Args:
            recording_id: 録音のid
            artists: タグに入っていた値
        """
        self._connection.execute(
            "INSERT OR REPLACE INTO artist_tags (recording_id, artists) VALUES (?, ?)",
            (recording_id, json.dumps(artists, ensure_ascii=False)),
        )

    def rebuild(self) -> None:
        """全録音の出演者を、今の規則と手直しで作り直す。

        ほかの録音に出ている名前も手がかりにするため、1件ずつではなくまとめて行う。
        """
        credits = self._load_credits()
        corrections = self._load_corrections()
        known = self._known_names(credits, corrections)
        people = PeopleRepository(self._connection)
        for recording_id, items in credits.items():
            names = [name for item in items for name in _resolve(item, corrections, known)]
            people.save_appearances(recording_id, to_performers(names))

    def correct(self, text: str, typed: str) -> bool:
        """区切り方の手直しを覚え、同じ表記の録音すべてに反映する。

        Args:
            text: 元の表記
            typed: 「、」で区切った正しい名前

        Returns:
            名前が1つもなければ、何もせずFalse
        """
        names = split_typed_names(typed)
        if not to_performers(names):
            return False
        self._connection.execute(
            "INSERT OR REPLACE INTO corrections (credit, names) VALUES (?, ?)",
            (text, json.dumps(names, ensure_ascii=False)),
        )
        self.rebuild()
        return True

    def reset(self, text: str) -> None:
        """手直しを取り消し、自動の区切りに戻す。

        Args:
            text: 元の表記
        """
        self._connection.execute("DELETE FROM corrections WHERE credit = ?", (text,))
        self.rebuild()

    def list_credits(self) -> list[dict]:
        """元の表記と、今の分け方の一覧を返す。

        Returns:
            表記順の一覧。推測が必要だったものはambiguousがTrueになる
        """
        credits = self._load_credits(only_existing=True)
        corrections = self._load_corrections()
        # 画面に出す分け方を実際のタグと揃えるため、手がかりは作り直しと同じ全録音から集める
        known = self._known_names(self._load_credits(), corrections)
        found: dict[str, dict] = {}
        for items in credits.values():
            for item in dict.fromkeys(items):
                entry = found.setdefault(
                    item.text,
                    {
                        "text": item.text,
                        "names": _resolve(item, corrections, known),
                        "corrected": item.text in corrections,
                        "ambiguous": item.is_ambiguous,
                        "count": 0,
                    },
                )
                entry["count"] += 1
        return sorted(found.values(), key=lambda entry: entry["text"])

    def _load_credits(self, only_existing: bool = False) -> dict[int, list[Credit]]:
        """録音ごとの出演者欄を読み込む。

        Args:
            only_existing: ファイルが見つかる録音だけに絞るか

        Returns:
            録音idをキーにした、確実な区切りで分けた出演者欄
        """
        condition = "WHERE r.file_state = 'ok'" if only_existing else ""
        rows = self._connection.execute(
            f"SELECT t.recording_id, t.artists FROM artist_tags t"
            f" JOIN recordings r ON r.id = t.recording_id {condition}"
        ).fetchall()
        return {row["recording_id"]: split_credits(json.loads(row["artists"])) for row in rows}

    def _load_corrections(self) -> dict[str, list[str]]:
        """手直しを、元の表記から引けるようにして返す。"""
        rows = self._connection.execute("SELECT credit, names FROM corrections")
        return {row["credit"]: json.loads(row["names"]) for row in rows}

    def _known_names(
        self, credits: dict[int, list[Credit]], corrections: dict[str, list[str]]
    ) -> set[str]:
        """1人と分かっている名前を集める。手直しや手動の追加で教わった名前も使う。

        Args:
            credits: 録音ごとの出演者欄
            corrections: 手直し

        Returns:
            名前の比較用文字列
        """
        items = [item for group in credits.values() for item in group]
        known = collect_known_names([item for item in items if item.text not in corrections])
        taught = [name for names in corrections.values() for name in names]
        taught += [row["raw"] for row in self._connection.execute("SELECT raw FROM guests")]
        return known | {to_key(performer.name) for performer in to_performers(taught)}


def _resolve(credit: Credit, corrections: dict[str, list[str]], known: set[str]) -> list[str]:
    """手直しがあればそれを、なければ規則を使って名前に分ける。

    Args:
        credit: 出演者欄の一部分
        corrections: 手直し
        known: 1人と分かっている名前

    Returns:
        1人ずつの表記
    """
    return corrections.get(credit.text) or split_names(credit, known)

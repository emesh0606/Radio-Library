"""画面に表示する録音一覧と、視聴状態を扱う。"""

import sqlite3
from datetime import datetime, timedelta

# ラジオの1日は朝5時に切り替わる。それより前は前日の「25時」などと表記する。
_DAY_START_HOUR = 5
_WEEKDAYS = "月火水木金土日"
# 誤って再生ボタンを押しただけで「途中」にならないようにする秒数
_MIN_LISTENED_SECONDS = 5
# 最後のCMや余白を聴かずに止めても、聴き終えたとみなす割合
_HEARD_RATIO = 0.97


class LibraryRepository:
    """録音一覧の取得と、視聴状態の更新を行う。"""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Args:
            connection: DB接続
        """
        self._connection = connection

    def list_recordings(self) -> list[dict]:
        """再生できる録音をすべて返す。絞り込みは画面側で行う。

        Returns:
            放送日時が新しい順の録音
        """
        performers = self._performers_by_recording()
        rows = self._connection.execute(
            """
            SELECT r.*, COALESCE(p.status, 'unheard') AS status,
                   COALESCE(p.position, 0) AS position, p.updated_at
            FROM recordings r LEFT JOIN playback p ON p.recording_id = r.id
            WHERE r.file_state = 'ok'
            ORDER BY r.broadcast_at DESC, r.id DESC
            """
        )
        return [
            {
                "id": row["id"],
                "station": row["station"],
                "program": row["program"],
                "programKey": row["program_key"],
                **describe_broadcast(row["broadcast_at"]),
                "duration": row["duration"],
                "isTimefree": bool(row["is_timefree"]),
                "performers": performers.get(row["id"], []),
                "status": row["status"],
                "position": row["position"],
                "playedAt": row["updated_at"],
            }
            for row in rows
        ]

    def get_path(self, recording_id: int) -> str | None:
        """録音ファイルのパスを返す。

        Args:
            recording_id: 録音のid

        Returns:
            パス。登録がなければNone
        """
        row = self._connection.execute(
            "SELECT path FROM recordings WHERE id = ?", (recording_id,)
        ).fetchone()
        return row["path"] if row else None

    def save_position(self, recording_id: int, position: float) -> dict | None:
        """再生位置を保存し、必要なら視聴状態を進める。

        Args:
            recording_id: 録音のid
            position: 再生位置（秒）

        Returns:
            保存後の状態と位置。登録がなければNone
        """
        row = self._connection.execute(
            """
            SELECT r.duration, COALESCE(p.status, 'unheard') AS status
            FROM recordings r LEFT JOIN playback p ON p.recording_id = r.id WHERE r.id = ?
            """,
            (recording_id,),
        ).fetchone()
        if row is None:
            return None
        status: str = row["status"]
        if row["duration"] > 0 and position >= row["duration"] * _HEARD_RATIO:
            # 次に再生したとき、終わりの数秒からではなく最初から始める
            status, position = "heard", 0
        elif status == "unheard":
            if position < _MIN_LISTENED_SECONDS:
                return {"status": status, "position": 0}
            status = "partial"
        self._save_playback(recording_id, status, position)
        return {"status": status, "position": position}

    def set_status(self, recording_ids: list[int], status: str) -> None:
        """選んだ録音を、まとめて未聴または聴取済みにする。

        Args:
            recording_ids: 録音のid
            status: 'unheard' または 'heard'
        """
        for recording_id in recording_ids:
            self._save_playback(recording_id, status, 0)

    def list_speeds(self) -> dict[str, float]:
        """番組ごとの再生速度を返す。"""
        rows = self._connection.execute("SELECT program_key, speed FROM program_speeds")
        return {row["program_key"]: row["speed"] for row in rows}

    def save_speed(self, program_key: str, speed: float) -> None:
        """番組の再生速度を覚える。

        Args:
            program_key: 番組の比較用文字列
            speed: 再生速度（1.0が等倍）
        """
        self._connection.execute(
            """
            INSERT INTO program_speeds (program_key, speed) VALUES (?, ?)
            ON CONFLICT (program_key) DO UPDATE SET speed = excluded.speed
            """,
            (program_key, speed),
        )

    def list_problems(self) -> dict[str, list[dict]]:
        """重複候補・読めないファイル・見つからないファイルを返す。

        Returns:
            種類ごとのファイル一覧
        """
        duplicates = self._connection.execute(
            """
            SELECT id, path, station, program, program_key, broadcast_at, duration, size
            FROM recordings r
            WHERE file_state = 'ok' AND broadcast_at IS NOT NULL AND EXISTS (
                SELECT 1 FROM recordings o
                WHERE o.id <> r.id AND o.file_state = 'ok' AND o.station = r.station
                  AND o.program_key = r.program_key AND o.broadcast_at = r.broadcast_at)
            ORDER BY broadcast_at DESC, station, program_key, id
            """
        )
        others = self._connection.execute(
            """
            SELECT id, path, file_state, error_reason FROM recordings
            WHERE file_state <> 'ok' ORDER BY path
            """
        ).fetchall()
        return {
            "duplicates": [
                {**dict(row), **describe_broadcast(row["broadcast_at"])} for row in duplicates
            ],
            "errors": [dict(row) for row in others if row["file_state"] == "error"],
            "missing": [dict(row) for row in others if row["file_state"] == "missing"],
        }

    def forget_missing(self, recording_ids: list[int]) -> None:
        """見つからなくなった録音の登録を、聴取履歴ごと消す。

        Args:
            recording_ids: 録音のid。ファイルが残っている録音のidは無視する
        """
        for recording_id in recording_ids:
            row = self._connection.execute(
                "SELECT 1 FROM recordings WHERE id = ? AND file_state = 'missing'", (recording_id,)
            ).fetchone()
            if row is None:
                continue
            # 録音を参照している表から先に消さないと、外部キーの制約でエラーになる
            for table in ("appearances", "artist_tags", "guests", "playback"):
                self._connection.execute(
                    f"DELETE FROM {table} WHERE recording_id = ?", (recording_id,)
                )
            self._connection.execute("DELETE FROM recordings WHERE id = ?", (recording_id,))

    def _performers_by_recording(self) -> dict[int, list[dict]]:
        """録音ごとの出演者を返す。

        Returns:
            録音idをキーにした出演者。同一人物の別表記は1人にまとめる
        """
        rows = self._connection.execute(
            """
            SELECT ap.recording_id, ap.is_guest, a.raw, p.id, p.name
            FROM all_appearances ap
            JOIN aliases a ON a.raw = ap.raw
            JOIN people p ON p.id = a.person_id AND p.hidden = 0
            ORDER BY ap.recording_id, ap.is_guest, ap.sort_order
            """
        )
        result: dict[int, dict[int, dict]] = {}
        for row in rows:
            person = result.setdefault(row["recording_id"], {}).setdefault(
                row["id"],
                {
                    "id": row["id"],
                    "name": row["name"],
                    "raws": [],
                    # タグの出演者が先に並ぶので、最初の行で「ゲストだけか」が決まる
                    "isGuest": bool(row["is_guest"]),
                },
            )
            person["raws"].append(row["raw"])
        return {recording_id: list(people.values()) for recording_id, people in result.items()}

    def _save_playback(self, recording_id: int, status: str, position: float) -> None:
        """視聴状態を書き込む。

        Args:
            recording_id: 録音のid
            status: 視聴状態
            position: 再生位置（秒）
        """
        self._connection.execute(
            """
            INSERT INTO playback (recording_id, status, position, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (recording_id) DO UPDATE SET
                status = excluded.status, position = excluded.position,
                updated_at = excluded.updated_at
            """,
            (recording_id, status, position, datetime.now().isoformat(timespec="seconds")),
        )


def describe_broadcast(broadcast_at: str | None) -> dict:
    """放送日時を、暦の表記と25時表記の両方にする。

    Args:
        broadcast_at: 'YYYY-MM-DDTHH:MM'。不明ならNone

    Returns:
        表示用の文字列と、検索に使う年月（月初の深夜は前月も含む）
    """
    if broadcast_at is None:
        return {"broadcastAt": None, "dateLabel": "日時不明", "lateNightLabel": "", "months": []}
    moment = datetime.fromisoformat(broadcast_at)
    months = [f"{moment:%Y-%m}"]
    late_night_label = ""
    if moment.hour < _DAY_START_HOUR:
        previous = moment - timedelta(days=1)
        late_night_label = (
            f"{previous:%m/%d}({_WEEKDAYS[previous.weekday()]}) "
            f"{moment.hour + 24}:{moment:%M}"
        )
        months = list(dict.fromkeys([*months, f"{previous:%Y-%m}"]))
    return {
        "broadcastAt": broadcast_at,
        "dateLabel": f"{moment:%Y/%m/%d}({_WEEKDAYS[moment.weekday()]}) {moment:%H:%M}",
        "lateNightLabel": late_night_label,
        "months": months,
    }

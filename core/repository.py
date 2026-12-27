"""スキャン結果をDBに保存する。"""

import os
import sqlite3
from pathlib import Path

from core.audio_file import AudioInfo
from core.credits import CreditRepository
from core.text import to_key


class ScanRepository:
    """録音ファイルの登録・更新を行う。"""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Args:
            connection: DB接続
        """
        self._connection = connection
        self._credits = CreditRepository(connection)

    def load_known(self) -> dict[str, sqlite3.Row]:
        """登録済みのファイルを、パスから引けるようにして返す。

        Returns:
            path_keyをキーにした登録内容
        """
        rows = self._connection.execute(
            """
            SELECT id, path, size, mtime_ns, fingerprint, file_state,
                   t.recording_id IS NOT NULL AS has_artists
            FROM recordings r LEFT JOIN artist_tags t ON t.recording_id = r.id
            """
        )
        return {path_key(row["path"]): row for row in rows}

    def save(
        self,
        recording_id: int | None,
        path: Path,
        stat: os.stat_result,
        fingerprint: str,
        info: AudioInfo | None,
        error_reason: str = "",
    ) -> None:
        """1ファイル分を登録または更新する。視聴状態は別の表なので影響しない。

        Args:
            recording_id: 更新する行のid。新規ならNone
            path: ファイルのパス
            stat: ファイルのサイズと更新日時
            fingerprint: 移動検出用のMD5
            info: 読み取った内容。読めなかった場合はNone
            error_reason: 読めなかった理由
        """
        values: dict[str, object] = {
            "path": str(path),
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "fingerprint": fingerprint,
            "file_state": "ok" if info else "error",
            "error_reason": error_reason,
        }
        if info:
            name = info.name
            values |= {
                "station": name.station,
                "program": name.program,
                "program_key": to_key(name.program),
                "broadcast_at": (
                    name.broadcast_at.isoformat(timespec="minutes") if name.broadcast_at else None
                ),
                "duration": info.duration,
                "is_timefree": int(name.is_timefree),
            }
        saved_id = self._upsert(recording_id, values)
        if info:
            self._credits.save_artists(saved_id, info.artists)

    def mark_missing(self, recording_ids: list[int]) -> None:
        """見つからなくなったファイルに印を付ける。

        Args:
            recording_ids: 対象のid
        """
        self._connection.executemany(
            "UPDATE recordings SET file_state = 'missing' WHERE id = ?",
            [(recording_id,) for recording_id in recording_ids],
        )

    def rebuild_performers(self) -> None:
        """保存した原文から、全録音の出演者を作り直す。"""
        self._credits.rebuild()

    def commit(self) -> None:
        """ここまでの変更を確定する。"""
        self._connection.commit()

    def _upsert(self, recording_id: int | None, values: dict[str, object]) -> int:
        """列名と値の組から、INSERTまたはUPDATEを行う。

        Args:
            recording_id: 更新する行のid。新規ならNone
            values: 列名（このファイル内の固定値のみ）と値

        Returns:
            保存した行のid
        """
        if recording_id is None:
            columns = ", ".join(values)
            marks = ", ".join("?" for _ in values)
            cursor = self._connection.execute(
                f"INSERT INTO recordings ({columns}) VALUES ({marks})", list(values.values())
            )
            return int(cursor.lastrowid or 0)
        assignments = ", ".join(f"{column} = ?" for column in values)
        self._connection.execute(
            f"UPDATE recordings SET {assignments} WHERE id = ?", [*values.values(), recording_id]
        )
        return recording_id


def path_key(path: str | Path) -> str:
    """パスの比較用文字列を作る。Windowsでは大文字・小文字を区別しない。

    Args:
        path: パス

    Returns:
        比較用の文字列
    """
    return os.path.normcase(os.path.abspath(path))

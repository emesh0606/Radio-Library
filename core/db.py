"""SQLiteへの接続を用意する。"""

import sqlite3
from pathlib import Path

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path: Path) -> sqlite3.Connection:
    """DBへ接続し、表がなければ作成する。

    Args:
        db_path: DBファイルのパス

    Returns:
        列名で値を取り出せる接続
    """
    connection = sqlite3.connect(db_path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    # スキャンの書き込み中でも、画面側の読み込みを待たせないため
    connection.execute("PRAGMA journal_mode = WAL")
    connection.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
    return connection

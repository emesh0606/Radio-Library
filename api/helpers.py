"""各APIで共通に使う処理。"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from sqlite3 import Connection
from typing import TypeVar

from flask import abort, request

from core.db import connect

_T = TypeVar("_T")


@contextmanager
def open_db(db_path: Path) -> Iterator[Connection]:
    """1リクエスト分のDB接続を開く。正常に終われば変更を確定する。

    Args:
        db_path: DBファイルのパス

    Yields:
        DB接続
    """
    connection = connect(db_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def read_field(name: str, expected: type[_T]) -> _T:
    """リクエストのJSONから、型を確かめて値を取り出す。

    Args:
        name: 項目名
        expected: 期待する型

    Returns:
        取り出した値。型が違う場合は400を返して中断する
    """
    body = request.get_json()
    value = body.get(name) if isinstance(body, dict) else None
    # 画面からは整数で届くこともあるため、小数の項目では整数も受け付ける
    if expected is float and type(value) is int:
        value = float(value)
    if type(value) is not expected:
        abort(400, f"{name}の値が正しくありません")
    return value


def read_list(name: str, expected: type[_T]) -> list[_T]:
    """リクエストのJSONから、要素の型を確かめてリストを取り出す。

    Args:
        name: 項目名
        expected: 要素の型

    Returns:
        取り出したリスト
    """
    values = read_field(name, list)
    if any(type(value) is not expected for value in values):
        abort(400, f"{name}の値が正しくありません")
    return values

"""スキャンを裏側で実行し、進み具合を画面へ伝える。"""

from contextlib import closing
from pathlib import Path
from threading import Lock, Thread

from loguru import logger

from core.db import connect
from core.indexer import Indexer
from core.repository import ScanRepository


class ScanJob:
    """同時に1つだけ動くスキャン処理。"""

    def __init__(self, db_path: Path) -> None:
        """
        Args:
            db_path: DBファイルのパス
        """
        self._db_path = db_path
        self._lock = Lock()
        self._state: dict = {
            "running": False, "done": 0, "total": 0, "result": None, "error": "", "revision": 0,
        }

    def start(self, roots: list[str], reread: bool = False) -> bool:
        """スキャンを始める。

        Args:
            roots: 対象フォルダ
            reread: Trueなら、変更のないファイルも読み直す

        Returns:
            始めたらTrue。すでに実行中ならFalse
        """
        with self._lock:
            if self._state["running"]:
                return False
            self._state |= {"running": True, "done": 0, "total": 0, "error": ""}
        Thread(target=self._run, args=(roots, reread), name="scan", daemon=True).start()
        return True

    def status(self) -> dict:
        """現在の進み具合を返す。"""
        with self._lock:
            return dict(self._state)

    def _run(self, roots: list[str], reread: bool) -> None:
        """別スレッドでスキャンを行う。

        Args:
            roots: 対象フォルダ
            reread: Trueなら、変更のないファイルも読み直す
        """
        changes: dict = {}
        try:
            # SQLiteの接続はスレッドをまたげないため、ここで開く
            with closing(connect(self._db_path)) as connection:
                indexer = Indexer(ScanRepository(connection))
                result = indexer.scan(roots, self._on_progress, reread)
            logger.info("スキャン完了: {}", result)
            changes = {"result": result.to_dict()}
        except Exception as error:
            # 裏側の失敗は画面に出ないと気付けないため、内容を状態に残す
            logger.exception("スキャンに失敗しました")
            changes = {"error": str(error)}
        finally:
            with self._lock:
                # revisionが変わったら、画面側は一覧を読み直す
                self._state |= {
                    **changes, "running": False, "revision": self._state["revision"] + 1,
                }

    def _on_progress(self, done: int, total: int) -> None:
        """進み具合を記録する。

        Args:
            done: 処理済み件数
            total: 全件数
        """
        with self._lock:
            self._state |= {"done": done, "total": total}

"""フォルダを調べ、変更のあった録音ファイルだけをDBへ反映する。"""

import os
import sqlite3
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from loguru import logger
from mutagen import MutagenError

from core.audio_file import make_fingerprint, read_audio
from core.repository import ScanRepository, path_key

_EXTENSION = ".m4a"
# 途中で終了しても、読み終えた分が無駄にならないようにこまめに確定する
_COMMIT_INTERVAL = 20


@dataclass
class ScanResult:
    """スキャン結果の件数。"""

    total: int = 0
    added: int = 0
    updated: int = 0
    moved: int = 0
    unchanged: int = 0
    errors: int = 0
    missing: int = 0
    unreadable_folders: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """画面へ渡すための辞書にする。"""
        return asdict(self)


class Indexer:
    """録音フォルダとDBの内容を揃える。"""

    def __init__(self, repository: ScanRepository) -> None:
        """
        Args:
            repository: 保存先
        """
        self._repository = repository

    def scan(
        self, roots: list[str], progress: Callable[[int, int], None], reread: bool = False
    ) -> ScanResult:
        """対象フォルダをまとめてスキャンする。

        Args:
            roots: 対象フォルダ
            progress: （処理済み件数, 全件数）を受け取る関数
            reread: Trueなら、変更のないファイルも読み直す

        Returns:
            件数のまとめ
        """
        result = ScanResult()
        paths = self._find_files(roots, result)
        known = self._repository.load_known()
        vanished = self._find_vanished(paths, known, result)
        result.total = len(paths)

        for number, (key, path) in enumerate(paths.items(), start=1):
            self._scan_one(path, known.get(key), vanished, result, reread)
            if number % _COMMIT_INTERVAL == 0:
                self._repository.commit()
            progress(number, result.total)

        self._repository.rebuild_performers()
        self._repository.mark_missing([row["id"] for row in vanished])
        self._repository.commit()
        result.missing = len(vanished)
        return result

    def _scan_one(
        self,
        path: Path,
        known: sqlite3.Row | None,
        vanished: list[sqlite3.Row],
        result: ScanResult,
        reread: bool,
    ) -> None:
        """1ファイルを処理する。

        Args:
            path: 対象ファイル
            known: 同じパスの登録内容。なければNone
            vanished: 今回見つからなかった登録。移動と分かれば取り除く
            result: 件数の加算先
            reread: Trueなら、変更がなくても読み直す
        """
        try:
            stat = path.stat()
            if known and not reread and _is_unchanged(known, stat):
                # 読めないままのファイルを「変更なし」と数えると、問題を見落とす
                if known["file_state"] == "error":
                    result.errors += 1
                else:
                    result.unchanged += 1
                return
            fingerprint = make_fingerprint(path, stat.st_size)
        except OSError as error:
            # 録音中などで開けないだけなら、登録済みの内容は残しておく
            logger.warning("ファイルを開けません: {} ({})", path, error)
            result.errors += 1
            return

        moved = None if known else _take_same_file(vanished, fingerprint)
        target = known or moved
        recording_id: int | None = target["id"] if target else None
        try:
            info = read_audio(path)
        except (MutagenError, OSError) as error:
            logger.warning("タグを読めません: {} ({})", path, error)
            self._repository.save(recording_id, path, stat, fingerprint, None, str(error))
            result.errors += 1
            return

        self._repository.save(recording_id, path, stat, fingerprint, info)
        if moved:
            result.moved += 1
        elif known:
            result.updated += 1
        else:
            result.added += 1

    def _find_files(self, roots: list[str], result: ScanResult) -> dict[str, Path]:
        """対象フォルダ以下のM4Aファイルを集める。

        Args:
            roots: 対象フォルダ
            result: 読めなかったフォルダの記録先

        Returns:
            path_keyをキーにしたファイルのパス
        """

        def _on_error(error: OSError) -> None:
            """読めないフォルダを記録する。"""
            logger.warning("フォルダを読めません: {}", error)
            result.unreadable_folders.append(str(error.filename))

        paths: dict[str, Path] = {}
        for root in roots:
            for folder, _, names in os.walk(root, onerror=_on_error):
                for name in names:
                    if name.lower().endswith(_EXTENSION):
                        path = Path(folder, name)
                        paths[path_key(path)] = path
        return paths

    def _find_vanished(
        self, paths: dict[str, Path], known: dict[str, sqlite3.Row], result: ScanResult
    ) -> list[sqlite3.Row]:
        """登録済みなのに見つからないファイルを探す。

        外付けドライブを外しているだけの場合に全件を「行方不明」にしないよう、
        読めなかったフォルダの中は判断を保留する。

        Args:
            paths: 今回見つかったファイル
            known: 登録済みのファイル
            result: 読めなかったフォルダの参照元

        Returns:
            見つからなかった登録内容
        """
        unreadable = tuple(
            os.path.join(path_key(folder), "") for folder in result.unreadable_folders
        )
        return [
            row
            for key, row in known.items()
            if key not in paths and not (unreadable and key.startswith(unreadable))
        ]


def _is_unchanged(known: sqlite3.Row, stat: os.stat_result) -> bool:
    """前回から変わっていないファイルかを調べる。

    Args:
        known: 登録内容
        stat: 現在のファイル情報

    Returns:
        読み直しが不要ならTrue
    """
    return (
        known["file_state"] != "missing"
        # 読めなかったファイルには原文がないので、それだけを理由に毎回読み直さない
        and (known["has_artists"] or known["file_state"] == "error")
        and known["size"] == stat.st_size
        and known["mtime_ns"] == stat.st_mtime_ns
    )


def _take_same_file(vanished: list[sqlite3.Row], fingerprint: str) -> sqlite3.Row | None:
    """見つからなかった登録から、中身が同じものを1件取り出す。

    Args:
        vanished: 見つからなかった登録（取り出した分は減る）
        fingerprint: 新しく見つかったファイルのMD5

    Returns:
        同じ中身の登録。なければNone
    """
    for index, row in enumerate(vanished):
        if row["fingerprint"] == fingerprint:
            return vanished.pop(index)
    return None

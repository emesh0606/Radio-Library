"""設定ファイルの読み書きと、データの保存場所を扱う。"""

import json
import os
from pathlib import Path
from threading import Lock


def data_dir() -> Path:
    """DB・設定・ログを置くフォルダを返す。

    Returns:
        RADIO_LIBRARY_HOMEがあればその場所、なければユーザーごとの標準の場所
    """
    if custom := os.environ.get("RADIO_LIBRARY_HOME"):
        return Path(custom)
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else Path.home() / ".local" / "share"
    return base / "radio-library"


class SettingsStore:
    """対象フォルダと音量を保存する。"""

    def __init__(self, path: Path) -> None:
        """
        Args:
            path: 設定ファイルのパス
        """
        self._path = path
        self._lock = Lock()

    def load_roots(self) -> list[str]:
        """対象フォルダを返す。未設定なら空のリスト。"""
        return list(self._load().get("roots", []))

    def save_roots(self, roots: list[str]) -> None:
        """対象フォルダを保存する。

        Args:
            roots: 対象フォルダ
        """
        self._save("roots", roots)

    def load_volume(self) -> float:
        """音量（0～1）を返す。未設定なら最大。"""
        return float(self._load().get("volume", 1.0))

    def save_volume(self, volume: float) -> None:
        """音量を保存する。

        Args:
            volume: 音量（0～1）
        """
        self._save("volume", volume)

    def _load(self) -> dict:
        """設定ファイルを読む。なければ空の辞書を返す。"""
        if not self._path.exists():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, name: str, value: object) -> None:
        """1項目だけを書き換える。

        Args:
            name: 項目名
            value: 値
        """
        # 音量とフォルダが同時に保存されても、片方の変更を消さないようにする
        with self._lock:
            settings = self._load() | {name: value}
            # 書き込み中に終了しても設定が壊れないよう、別名で書いてから置き換える
            temporary = self._path.with_suffix(".tmp")
            content = json.dumps(settings, ensure_ascii=False, indent=2)
            temporary.write_text(content, encoding="utf-8")
            temporary.replace(self._path)

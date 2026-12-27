"""M4Aファイルを読む。録音ファイルには一切書き込まない。"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from mutagen.mp4 import MP4

from core.naming import RecordingName, parse_name
from core.performers import Performer, parse_performers

_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class AudioInfo:
    """1つの録音ファイルから読み取った内容。"""

    name: RecordingName
    performers: list[Performer]
    duration: float


def read_audio(path: Path) -> AudioInfo:
    """タグとファイル名から録音の情報を読み取る。

    Args:
        path: M4Aファイルのパス

    Returns:
        番組情報・出演者・長さ

    Raises:
        mutagen.MutagenError: M4Aとして読めない場合
    """
    audio = MP4(path)
    tags = audio.tags or {}
    name = parse_name(
        stem=path.stem,
        title=_first(tags, "\xa9nam"),
        album=_first(tags, "\xa9alb"),
        folder=path.parent.name,
    )
    artists = [str(value) for value in tags.get("\xa9ART", [])]
    return AudioInfo(name, parse_performers(artists), float(audio.info.length))


def make_fingerprint(path: Path, size: int) -> str:
    """移動・改名されたファイルを見つけるためのMD5を作る。

    数百本の録音を全部読むと初回スキャンに時間がかかるため、
    ファイルサイズと先頭・末尾の1MBずつだけを使う。

    Args:
        path: 対象ファイル
        size: ファイルサイズ

    Returns:
        16進数のMD5
    """
    digest = hashlib.md5(str(size).encode(), usedforsecurity=False)
    with path.open("rb") as stream:
        digest.update(stream.read(_CHUNK_SIZE))
        if size > _CHUNK_SIZE:
            stream.seek(max(_CHUNK_SIZE, size - _CHUNK_SIZE))
            digest.update(stream.read())
    return digest.hexdigest()


def _first(tags: dict, key: str) -> str:
    """タグの先頭の値を文字列で返す。

    Args:
        tags: mutagenのタグ
        key: タグの名前

    Returns:
        前後の空白を除いた値。なければ空文字
    """
    values = tags.get(key) or [""]
    return str(values[0]).strip()

"""らじれこのファイル名とタイトルから、番組名や放送日時を読み取る。"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from core.text import to_display, to_key

# 例: [FMAICHI]苺ひなのVery Berry Field(TimeFree)_20260410030000.m4a
# 末尾の「(1)」「 - コピー」は、Windowsで複製したときに付くもの。
_FILE_NAME = re.compile(
    r"^(?:\[(?P<station>[^\]]+)\])?(?P<program>.+?)"
    r"_(?P<stamp>\d{14}|\d{12})(?:\s*\(\d+\)|\s*-\s*コピー.*)?$"
)
_LEADING_STATION = re.compile(r"^\[(?P<station>[^\]]+)\](?P<program>.+)$")
_TITLE_STAMP = re.compile(r"^(?P<program>.*?)[\s_]*(?P<stamp>\d{14}|\d{12})$")
# カッコ付きだけを対象にする。「ラジオ2.0」の「2」まで消さないため
_COPY_NUMBER = re.compile(r"\s*\(\d+\)$")
_TIMEFREE = re.compile(r"\s*[(（]TimeFree[)）]\s*", re.IGNORECASE)


@dataclass(frozen=True)
class RecordingName:
    """名前から読み取れた番組情報。"""

    station: str
    program: str
    broadcast_at: datetime | None
    is_timefree: bool


def parse_name(stem: str, title: str, album: str, folder: str) -> RecordingName:
    """ファイル名とタグを組み合わせて番組情報を決める。

    Args:
        stem: 拡張子を除いたファイル名
        title: タイトルタグ（なければ空文字）
        album: アルバムタグ（なければ空文字）
        folder: ファイルが入っているフォルダ名

    Returns:
        番組情報。日時が読み取れないときはbroadcast_atがNoneになる
    """
    matched = _FILE_NAME.match(stem) or _LEADING_STATION.match(stem)
    parts = matched.groupdict() if matched else {}
    titled = _TITLE_STAMP.match(title.strip())

    program = _decide_program(
        parts.get("program") or stem, titled["program"] if titled else ""
    )

    return RecordingName(
        station=to_display(album or parts.get("station") or folder),
        program=program,
        broadcast_at=_decide_broadcast_at(
            parts.get("stamp") or "", titled["stamp"] if titled else ""
        ),
        is_timefree=bool(_TIMEFREE.search(stem)),
    )


def _decide_program(file_program: str, title_program: str) -> str:
    """ファイル名を基準に番組名を決める。途中で切れていればタイトルで補う。

    番組名に「.」があると、らじれこのファイル名はそこから後ろ（日時を含む）が
    拡張子とみなされて消えることがある。
    例: Devil ANTHEM.の「でびラジ」 → Devil ANTHEM.m4a

    Args:
        file_program: ファイル名から取り出した番組名
        title_program: タイトルから日時を除いた番組名

    Returns:
        表示用の番組名
    """
    from_file = to_display(_TIMEFREE.sub(" ", file_program))
    from_title = to_display(_TIMEFREE.sub(" ", title_program))
    # 同じ名前が並んだときに付く「(1)」は、切れた名前の比較の邪魔になる
    beginning = to_key(_COPY_NUMBER.sub("", from_file))
    is_cut_off = to_key(from_title).startswith(beginning + ".")
    return from_title if is_cut_off else from_file


def _decide_broadcast_at(file_stamp: str, title_stamp: str) -> datetime | None:
    """ファイル名とタイトルの日時から、放送開始の日時を決める。

    通常録音のファイル名は「02:59:46」のような録音開始時刻なので、
    そのまま使うと放送日時が1分ずれ、月末の深夜なら月まで変わってしまう。

    Args:
        file_stamp: ファイル名の日時
        title_stamp: タイトル末尾の日時

    Returns:
        分単位の放送日時。どちらも読めなければNone
    """
    from_file = _parse_stamp(file_stamp)
    from_title = _parse_stamp(title_stamp)
    if from_file is None:
        return _round_to_minute(from_title) if from_title else None
    # タイトルがファイル名の秒を切り捨てただけの値なら、それも録音開始時刻とみなす
    if from_title and from_title != from_file.replace(second=0):
        return _round_to_minute(from_title)
    return _round_to_minute(from_file)


def _parse_stamp(stamp: str) -> datetime | None:
    """12桁または14桁の数字を日時にする。

    Args:
        stamp: YYYYMMDDHHMM または YYYYMMDDHHMMSS

    Returns:
        日時。空文字や、存在しない日付ならNone
    """
    try:
        return datetime.strptime(stamp.ljust(14, "0"), "%Y%m%d%H%M%S") if stamp else None
    except ValueError:
        return None


def _round_to_minute(moment: datetime) -> datetime:
    """最も近い「分」に丸める。

    Args:
        moment: 秒を含む日時

    Returns:
        秒を0にした日時
    """
    return (moment + timedelta(seconds=30)).replace(second=0)

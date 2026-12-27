"""出演者欄を1人ずつに分ける。カッコ内のグループ名も、1組の出演者として扱う。"""

import re
from dataclasses import dataclass

from core.text import to_display, to_key

# 空白1つは「山内 瑞葵」のような姓名の間なので、2つ以上だけを区切りとみなす。
_SEPARATOR = re.compile(r"\s{2,}|[、，;；／\r\n]")
_BRACKETS = re.compile(r"[(（]([^()（）]*)[)）]")
_GROUP_SEPARATOR = re.compile(r"[、，,/／]")


@dataclass(frozen=True)
class Performer:
    """出演者1人（または1組）分の表記。"""

    raw: str
    name: str

    @property
    def match_key(self) -> str:
        """同一人物かを自動判定するための文字列。"""
        return to_key(self.name)


def parse_performers(artists: list[str]) -> list[Performer]:
    """参加アーティストの値を、出演者のリストにする。

    Args:
        artists: タグに入っていた値（1つの値に複数人が入ることもある）

    Returns:
        書かれていた順の出演者。同じ表記の重複は除く
    """
    found: dict[str, Performer] = {}
    for artist in artists:
        for raw in _split(artist):
            for performer in _parse_one(raw):
                found.setdefault(performer.raw, performer)
    return list(found.values())


def _split(artist: str) -> list[str]:
    """カッコの中では区切らずに、出演者欄を分割する。

    Args:
        artist: 「A（X、Y）  B」のような文字列

    Returns:
        1人ずつの表記
    """
    # 「伊藤百花  （AKB48）」のように空いていても、名前とカッコを離さない
    text = re.sub(r"\s+(?=[(（])", "", artist)
    pieces: list[str] = []
    start = 0
    for separator in _SEPARATOR.finditer(text):
        before = text[: separator.start()]
        is_inside_brackets = len(re.findall(r"[(（]", before)) > len(re.findall(r"[)）]", before))
        if not is_inside_brackets:
            pieces.append(text[start : separator.start()])
            start = separator.end()
    pieces.append(text[start:])
    return [piece.strip() for piece in pieces if piece.strip()]


def _parse_one(raw: str) -> list[Performer]:
    """1人分の表記から、本人とカッコ内のグループを取り出す。

    本人の表記にはカッコを残す。同姓同名の別人を、後から分けられるようにするため。

    Args:
        raw: 「伊藤百花（AKB48）」のような表記

    Returns:
        本人、グループの順の出演者
    """
    pairs = [(raw, _BRACKETS.sub(" ", raw))]
    for inside in _BRACKETS.findall(raw):
        pairs += [(group.strip(), group) for group in _GROUP_SEPARATOR.split(inside)]
    return [Performer(source, name) for source, text in pairs if (name := to_display(text))]

"""出演者欄を1人ずつに分ける規則。カッコ内のグループ名も、1組の出演者として扱う。

日本語解析は使わない。芸名は辞書に載っておらず、間違えた理由も分かりにくいため、
単純な規則で分けて、外れたものは画面から直してもらう。
"""

import re
from dataclasses import dataclass

from core.text import to_display, to_key

_SEPARATOR = re.compile(r"\s{2,}|[、，;；／\r\n]")
_SPACE = re.compile(r"\s+")
_DOT = re.compile(r"\s*[・･]\s*")
_BRACKETS = re.compile(r"[(（]([^()（）]*)[)）]")
_GROUP_SEPARATOR = re.compile(r"[、，,/／]")

# 出演者ではなく、役割を表す語。「ゲスト：」のような形で区切りとして使われる。
_GUEST = r"(?:スペシャル|マンスリー|シークレット|本日の|今日の|今週の|今夜の)?ゲスト|(?<![A-Za-z])GUEST"
_ROLE = (
    rf"(?:{_GUEST}|メインパーソナリティー?|パーソナリティー?|ナビゲーター|アシスタント"
    r"|ナレーター|ナレーション|コメンテーター|声の出演|出演者?|進行|司会"
    r"|(?<![A-Za-zＡ-Ｚ])(?:MC|ＭＣ|DJ|ＤＪ))"
)
_ROLE_ONLY = re.compile(_ROLE, re.IGNORECASE)
_LABEL = re.compile(
    rf"[＜<〈《【\[]\s*{_ROLE}\s*[＞>〉》】\]]\s*[:：]?\s*"
    rf"|{_ROLE}\s*[:：]\s*"
    # 「（ゲスト）新井」は見出し、「新井（ゲスト）」は補足なので、直後に名前があるときだけ
    rf"|[(（]{_ROLE}[)）](?=[^\s、，;；／])"
    # 「DJ 松永」のような芸名を壊さないよう、空白だけで区切るのはゲストに限る
    rf"|(?:^|(?<=\s))(?:{_GUEST})\s+",
    re.IGNORECASE,
)

# これ以上の長さなら、姓や名の片方ではなく1人分の名前とみなす文字数
_FULL_NAME_LENGTH = 4
# 単独で出ている名前を手がかりにするときの最低文字数。短い語は姓や名と重なりやすい
_KNOWN_NAME_LENGTH = 3
_LATIN = re.compile(r"[!-~\s]+")
_KATAKANA = re.compile(r"[ァ-ヶーｦ-ﾟ・･\s]+")


@dataclass(frozen=True)
class Performer:
    """出演者1人（または1組）分の表記。"""

    raw: str
    name: str

    @property
    def match_key(self) -> str:
        """同一人物かを自動判定するための文字列。"""
        return to_key(self.name)


@dataclass(frozen=True)
class Credit:
    """確実な区切りで分けた、出演者欄の一部分。手直しはこの単位で覚える。"""

    text: str
    has_label: bool  # 「ゲスト：」などの見出しの後ろにあるか

    @property
    def is_ambiguous(self) -> bool:
        """1人か複数人かを、推測で決める必要があるか。"""
        return bool(_find_outside_brackets(_SPACE, self.text)) or bool(_DOT.search(self.text))


def split_credits(artists: list[str]) -> list[Credit]:
    """参加アーティストの値を、見出しや「、」などの確実な区切りで分ける。

    Args:
        artists: タグに入っていた値（1つの値に複数人が入ることもある）

    Returns:
        書かれていた順の部分
    """
    credits: list[Credit] = []
    for artist in artists:
        # 「伊藤百花  （AKB48）」のように空いていても、名前とカッコを離さない
        text = re.sub(r"\s+(?=[(（])", "", artist.strip())
        for index, section in enumerate(_split_by(_LABEL, text)):
            credits += [
                Credit(piece.strip(), has_label=index > 0)
                for piece in _split_by(_SEPARATOR, section)
                if piece.strip()
            ]
    return credits


def split_names(credit: Credit, known: set[str]) -> list[str]:
    """空白1つや「・」でつながった部分を、1人ずつに分ける。

    Args:
        credit: 出演者欄の一部分
        known: ほかの録音に単独で出ている名前（比較用文字列）

    Returns:
        1人ずつの表記。分け方が決められなければ、元のまま1つで返す
    """
    dotted = [piece for piece in _DOT.split(credit.text) if piece]
    # 「アイナ・ジ・エンド」のような、カタカナだけの名前は分けない
    if len(dotted) > 1 and not _KATAKANA.fullmatch(credit.text):
        is_list = credit.has_label or all(_is_full_name(piece, known) for piece in dotted)
        if is_list and not _is_inside_brackets(credit.text, _DOT):
            return [name for piece in dotted for name in _split_by_space(piece, known)]
    return _split_by_space(credit.text, known)


def split_typed_names(text: str) -> list[str]:
    """画面で入力された名前を分ける。推測はせず、「、」などの明確な区切りだけを使う。

    Args:
        text: 「伊藤百花、花田藍衣」のような入力

    Returns:
        1人ずつの表記
    """
    pieces = _split_by(_SEPARATOR, re.sub(r"\s+(?=[(（])", "", text.strip()))
    return [piece.strip() for piece in pieces if piece.strip()]


def to_performers(names: list[str]) -> list[Performer]:
    """1人ずつの表記から、本人とカッコ内のグループを取り出す。

    本人の表記にはカッコを残す。同姓同名の別人を、後から分けられるようにするため。

    Args:
        names: 「伊藤百花（AKB48）」のような表記

    Returns:
        本人、グループの順の出演者。同じ表記の重複は除く
    """
    found: dict[str, Performer] = {}
    for raw in names:
        pairs = [(raw, _BRACKETS.sub(" ", raw))]
        for inside in _BRACKETS.findall(raw):
            groups = _GROUP_SEPARATOR.split(_LABEL.sub("", inside))
            # 「（MC）」「（ゲスト）」は役割なので、出演者にしない
            pairs += [
                (group.strip(), group)
                for group in groups
                if not _ROLE_ONLY.fullmatch(group.strip())
            ]
        for source, text in pairs:
            if name := to_display(text):
                found.setdefault(source, Performer(source, name))
    return list(found.values())


def collect_known_names(credits: list[Credit]) -> set[str]:
    """推測なしで1人と分かる名前を集める。

    Args:
        credits: 全録音の出演者欄

    Returns:
        名前の比較用文字列
    """
    return {
        performer.match_key
        for credit in credits
        if not credit.is_ambiguous
        for performer in to_performers([credit.text])
    }


def _split_by_space(text: str, known: set[str]) -> list[str]:
    """空白1つが、姓名の間か人の間かを文字数などから判断して分ける。

    Args:
        text: 「伊藤百花 花田藍衣」のような文字列
        known: 単独で出ている名前

    Returns:
        1人ずつの表記。決められなければ元のまま1つで返す
    """
    units = _join_same_script(_split_by(_SPACE, text), known)
    has_known = any(_is_known(unit, known) for unit in units)
    names: list[str] = []
    waiting = ""  # 姓かもしれない短い語。次の短い語と組にする
    for unit in units:
        if not waiting and _is_full_name(unit, known):
            names.append(unit)
        elif _is_full_name(unit, known):
            # 「佐々木 さくらこ」と「小関舞 伊藤百花」は、手がかりがなければ区別できない
            if not (has_known and _name_length(waiting) >= _KNOWN_NAME_LENGTH):
                return [text]
            names += [waiting, unit]
            waiting = ""
        elif waiting:
            names.append(f"{waiting} {unit}")
            waiting = ""
        else:
            waiting = unit
    if waiting:
        if not (has_known and _name_length(waiting) >= _KNOWN_NAME_LENGTH):
            return [text]
        names.append(waiting)
    # 1人だけなら、間の空白が全角かどうかも含めて元の表記を保つ
    return names if len(names) > 1 else [text]


def _join_same_script(parts: list[str], known: set[str]) -> list[str]:
    """「MISS MERCY」のように、続いた英字同士・カタカナ同士を1つに戻す。

    Args:
        parts: 空白で分けた語
        known: 単独で出ている名前（つなげない）

    Returns:
        つなげ直した語
    """
    units: list[str] = []
    for part in parts:
        previous = units[-1] if units else ""
        is_same = any(
            script.fullmatch(_strip_brackets(previous)) and script.fullmatch(_strip_brackets(part))
            for script in (_LATIN, _KATAKANA)
        )
        if is_same and not _is_known(previous, known) and not _is_known(part, known):
            units[-1] = f"{previous} {part}"
        else:
            units.append(part)
    return units


def _is_full_name(text: str, known: set[str]) -> bool:
    """1人分の名前とみなせるか。"""
    return _name_length(text) >= _FULL_NAME_LENGTH or _is_known(text, known)


def _is_known(text: str, known: set[str]) -> bool:
    """ほかの録音に、単独の出演者として出ているか。"""
    return _name_length(text) >= _KNOWN_NAME_LENGTH and to_key(_strip_brackets(text)) in known


def _name_length(text: str) -> int:
    """カッコの中を除いた文字数を返す。"""
    return len(to_key(_strip_brackets(text)))


def _strip_brackets(text: str) -> str:
    """カッコとその中身を取り除く。"""
    return _BRACKETS.sub("", text)


def _split_by(pattern: re.Pattern[str], text: str) -> list[str]:
    """カッコの中を避けて、文字列を分ける。

    Args:
        pattern: 区切り
        text: 分ける文字列

    Returns:
        区切りを除いた部分（空文字も含む）
    """
    pieces: list[str] = []
    start = 0
    for separator in _find_outside_brackets(pattern, text):
        pieces.append(text[start : separator.start()])
        start = separator.end()
    return [*pieces, text[start:]]


def _is_inside_brackets(text: str, pattern: re.Pattern[str]) -> bool:
    """カッコの中に区切りがあるか。"""
    return len(_find_outside_brackets(pattern, text)) < len(pattern.findall(text))


def _find_outside_brackets(pattern: re.Pattern[str], text: str) -> list[re.Match[str]]:
    """カッコの外にある区切りだけを探す。

    Args:
        pattern: 区切り
        text: 探す文字列

    Returns:
        見つかった区切り
    """
    return [
        found
        for found in pattern.finditer(text)
        if len(re.findall(r"[(（]", text[: found.start()]))
        <= len(re.findall(r"[)）]", text[: found.start()]))
    ]

"""全角・半角などの表記ゆれを吸収する。"""

import re
import unicodedata

# 記号まで変換すると「！」や「☆」など番組名の見た目が変わるため、
# 表示用に直すのは全角英数字・ハイフン・半角カナ・全角空白だけにする。
_WIDTH_VARIANTS = re.compile(r"[０-９Ａ-Ｚａ-ｚ－\u3000]+|[\uff61-\uff9f]+")


def to_display(text: str) -> str:
    """見た目を保ったまま、英数字を半角に、カナを全角に揃える。

    Args:
        text: 元の文字列

    Returns:
        画面表示用の文字列
    """
    unified = _WIDTH_VARIANTS.sub(lambda m: unicodedata.normalize("NFKC", m.group()), text)
    return re.sub(r"\s+", " ", unified).strip()


def to_key(text: str) -> str:
    """空白・全角半角・大文字小文字の違いを無視した、比較用の文字列を作る。

    Args:
        text: 元の文字列

    Returns:
        同一判定に使う文字列（表示には使わない）
    """
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()

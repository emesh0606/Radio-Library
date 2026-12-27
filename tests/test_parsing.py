"""ファイル名と出演者欄の読み取りを確かめる。"""

import pytest

from core.library import describe_broadcast
from core.naming import parse_name
from core.performers import (
    collect_known_names,
    split_credits,
    split_names,
    split_typed_names,
    to_performers,
)


@pytest.mark.parametrize(
    ("stem", "title", "expected"),
    [
        (
            "[ＪＲＴ四国放送]はじまれ未来！ＲＥ-ＧＥｎｉｃ　ｒａｄｉｏ(TimeFree)_20260813164000",
            "",
            ("JRT四国放送", "はじまれ未来！RE-GEnic radio", "2026-08-13T16:40", True),
        ),
        (
            "[FMFUJI]GIRLS GIRLS GIRLS =RED ZONE=Devil ANTHEM.の「でびラジ」(TimeFree)_20261204230000",
            "",
            ("FMFUJI", "GIRLS GIRLS GIRLS =RED ZONE=Devil ANTHEM.の「でびラジ」",
             "2026-12-04T23:00", True),
        ),
        # 通常録音は開始が少し早い。月末の深夜でも翌月に直ること
        ("番組_20261031235946", "", ("folder", "番組", "2026-11-01T00:00", False)),
        # タイトルが放送時刻でも、録音開始時刻でも、同じ結果になること
        ("番組_20260612025946", "番組 202606120300",
         ("folder", "番組", "2026-06-12T03:00", False)),
        ("番組_20260612025946", "番組 202606120259",
         ("folder", "番組", "2026-06-12T03:00", False)),
        ("番組_202606120300", "", ("folder", "番組", "2026-06-12T03:00", False)),
        ("番組_20260612030000 (1)", "", ("folder", "番組", "2026-06-12T03:00", False)),
        # 「.」より後ろがファイル名から消えていても、タイトルで補えること
        ("[FMFUJI]GIRLS GIRLS GIRLS =RED ZONE=Devil ANTHEM",
         "GIRLS GIRLS GIRLS =RED ZONE=Devil ANTHEM.の「でびラジ」 202612252300",
         ("FMFUJI", "GIRLS GIRLS GIRLS =RED ZONE=Devil ANTHEM.の「でびラジ」",
          "2026-12-25T23:00", False)),
        ("[FMFUJI]Devil ANTHEM(1)", "Devil ANTHEM.の「でびラジ」 202612252300",
         ("FMFUJI", "Devil ANTHEM.の「でびラジ」", "2026-12-25T23:00", False)),
        ("ラジオ2", "ラジオ2.0 202612252300", ("folder", "ラジオ2.0", "2026-12-25T23:00", False)),
        ("日時なしの番組", "", ("folder", "日時なしの番組", None, False)),
        ("番組_20261399999999", "", ("folder", "番組", None, False)),
    ],
)
def test_parse_name(stem: str, title: str, expected: tuple) -> None:
    """実際のファイル名の形式を読み取れること。"""
    name = parse_name(stem, title, "", "folder")
    when = name.broadcast_at.isoformat(timespec="minutes") if name.broadcast_at else None
    assert (name.station, name.program, when, name.is_timefree) == expected


def test_album_is_used_first() -> None:
    """放送局はアルバムを優先すること。"""
    assert parse_name("[A]番組_202601010000", "", "ＨＢＣラジオ", "C").station == "HBCラジオ"


@pytest.mark.parametrize(
    ("artist", "expected"),
    [
        ("山内 瑞葵  小栗 有以", ["山内 瑞葵", "小栗 有以"]),
        ("上々軍団  小関舞", ["上々軍団", "小関舞"]),
        ("伊藤　百花", ["伊藤 百花"]),
        ("伊藤百花（AKB48）", ["伊藤百花", "AKB48"]),
        ("伊藤百花  (ＡＫＢ４８)", ["伊藤百花", "AKB48"]),
        ("Ａ子（X、Y）、Ｂ子（X）", ["A子", "X", "Y", "B子"]),
        ("Ａ子（）", ["A子"]),
        ("", []),
        # 空白1つは、文字数から姓名の間か人の間かを決める
        ("伊藤百花 花田藍衣", ["伊藤百花", "花田藍衣"]),
        ("土谷隼人 伊勢鈴蘭  ななめ45°  アンジュルム  ＜ゲスト＞SHUKA・KAREN  MISS MERCY",
         ["土谷隼人", "伊勢鈴蘭", "ななめ45°", "アンジュルム", "SHUKA", "KAREN", "MISS MERCY"]),
        ("山内 瑞葵 小栗 有以", ["山内 瑞葵", "小栗 有以"]),
        ("山内 瑞葵 花田藍衣", ["山内 瑞葵", "花田藍衣"]),
        ("伊藤百花（AKB48） 花田藍衣", ["伊藤百花", "AKB48", "花田藍衣"]),
        ("佐々木 さくらこ", ["佐々木 さくらこ"]),
        ("五十嵐 ひかる", ["五十嵐 ひかる"]),
        ("DJ 松永", ["DJ 松永"]),
        ("レオナルド ディカプリオ", ["レオナルド ディカプリオ"]),
        # 見出しは区切りとして使い、出演者にはしない
        ("KAIRYU 櫻坂46 ゲスト：青山なぎさ・大熊和奏",
         ["KAIRYU", "櫻坂46", "青山なぎさ", "大熊和奏"]),
        ("ゲスト：新井彩永・行天優莉奈", ["新井彩永", "行天優莉奈"]),
        ("ゲスト：アイナ・ジ・エンド", ["アイナ・ジ・エンド"]),
        ("ジョン・スミス", ["ジョン・スミス"]),
        ("ＭＣ：山内 瑞葵　ゲスト：小関舞", ["山内 瑞葵", "小関舞"]),
        ("（ゲスト）新井彩永・行天優莉奈", ["新井彩永", "行天優莉奈"]),
        ("新井彩永（ゲスト）、小関舞（MC）", ["新井彩永", "小関舞"]),
    ],
)
def test_split_performers(artist: str, expected: list[str]) -> None:
    """人とグループを、同じ出演者として取り出せること。"""
    assert _names(artist, []) == expected


def _names(artist: str, others: list[str]) -> list[str]:
    """ほかの録音も手がかりにして、出演者名を取り出す。"""
    known = collect_known_names(split_credits([artist, *others]))
    pieces = [name for credit in split_credits([artist]) for name in split_names(credit, known)]
    return [performer.name for performer in to_performers(pieces)]


def test_known_name_helps_to_split() -> None:
    """3文字の名前でも、ほかの録音に単独で出ていれば分けられること。"""
    assert _names("苺ひな 小関舞", []) == ["苺ひな 小関舞"]
    assert _names("苺ひな 小関舞", ["苺ひな"]) == ["苺ひな", "小関舞"]
    assert _names("上々軍団 小関舞", ["小関舞"]) == ["上々軍団", "小関舞"]


def test_typed_names_are_not_guessed() -> None:
    """手で入力した名前は、空白1つや「・」で勝手に分けないこと。"""
    assert split_typed_names("伊藤百花 花田藍衣、ジョン・スミス") == ["伊藤百花 花田藍衣", "ジョン・スミス"]


def test_same_person_has_same_key() -> None:
    """3通りの表記が、同じ人物と判定されること。"""
    raws = ["伊藤百花", "伊藤　百花", "伊藤百花（AKB48）"]
    assert len({p.match_key for p in to_performers(raws)} - {"akb48"}) == 1


def test_late_night_belongs_to_both_months() -> None:
    """月初の深夜番組が、両方の月で見つかること。"""
    result = describe_broadcast("2026-12-01T01:00")
    assert result["dateLabel"] == "2026/12/01(火) 01:00"
    assert result["lateNightLabel"] == "11/30(月) 25:00"
    assert result["months"] == ["2026-12", "2026-11"]

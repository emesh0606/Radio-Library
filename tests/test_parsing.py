"""ファイル名と出演者欄の読み取りを確かめる。"""

import pytest

from core.library import describe_broadcast
from core.naming import parse_name
from core.performers import parse_performers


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
    ],
)
def test_parse_performers(artist: str, expected: list[str]) -> None:
    """人とグループを、同じ出演者として取り出せること。"""
    assert [p.name for p in parse_performers([artist])] == expected


def test_same_person_has_same_key() -> None:
    """3通りの表記が、同じ人物と判定されること。"""
    raws = ["伊藤百花", "伊藤　百花", "伊藤百花（AKB48）"]
    assert len({p.match_key for p in parse_performers(raws)} - {"akb48"}) == 1


def test_late_night_belongs_to_both_months() -> None:
    """月初の深夜番組が、両方の月で見つかること。"""
    result = describe_broadcast("2026-12-01T01:00")
    assert result["dateLabel"] == "2026/12/01(火) 01:00"
    assert result["lateNightLabel"] == "11/30(月) 25:00"
    assert result["months"] == ["2026-12", "2026-11"]

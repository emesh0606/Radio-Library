"""スキャン・名寄せ・視聴状態を、実際のM4AファイルとAPIで確かめる。"""

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from flask.testing import FlaskClient
from mutagen.mp4 import MP4

from api import AppContext, create_app
from core.db import connect
from core.indexer import Indexer, ScanResult
from core.repository import ScanRepository
from core.scan_job import ScanJob
from core.settings import SettingsStore

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpegが必要")
_WRITE = {"X-Radio-Library": "1"}


@pytest.fixture
def radio(tmp_path: Path) -> Path:
    """録音フォルダを用意する。"""
    folder = tmp_path / "radio"
    folder.mkdir()
    return folder


@pytest.fixture
def scan(tmp_path: Path, radio: Path) -> Callable[[], ScanResult]:
    """スキャンを実行する関数を返す。"""

    def _scan() -> ScanResult:
        connection = connect(tmp_path / "db.sqlite3")
        try:
            return Indexer(ScanRepository(connection)).scan([str(radio)], lambda *_: None)
        finally:
            connection.close()

    return _scan


@pytest.fixture
def client(tmp_path: Path) -> FlaskClient:
    """API呼び出し用のクライアントを返す。"""
    db_path = tmp_path / "db.sqlite3"
    settings = SettingsStore(tmp_path / "settings.json")
    return create_app(AppContext(db_path, settings, ScanJob(db_path), tmp_path)).test_client()


def _make(path: Path, artist: str, frequency: int = 440) -> Path:
    """100秒の録音ファイルを作る。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    source = f"sine=frequency={frequency}:duration=100"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-b:a", "24k", str(path)], check=True
    )
    audio = MP4(path)
    audio["\xa9ART"] = [artist]
    audio["\xa9alb"] = ["文化放送"]
    audio.save()
    return path


def _list(client: FlaskClient) -> list[dict]:
    """録音一覧を取得する。"""
    return client.get("/api/recordings").json["recordings"]


def test_scan_is_incremental_and_keeps_history(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """2回目は読み飛ばし、移動しても再生位置が残り、録音ファイルは変わらないこと。"""
    path = _make(radio / "A_20261224010000.m4a", "伊藤百花")
    original = path.read_bytes()
    assert scan().added == 1
    assert scan().unchanged == 1

    recording_id = _list(client)[0]["id"]
    client.put(f"/api/recordings/{recording_id}/playback", json={"position": 42}, headers=_WRITE)
    (radio / "sub").mkdir()
    moved = path.rename(radio / "sub" / path.name)
    assert scan().moved == 1
    assert (_list(client)[0]["id"], _list(client)[0]["position"]) == (recording_id, 42)
    assert moved.read_bytes() == original

    content = moved.read_bytes()
    moved.unlink()
    assert scan().missing == 1
    assert _list(client) == []
    moved.write_bytes(content)
    scan()
    assert _list(client)[0]["position"] == 42


def test_disconnected_drive_is_not_missing(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """フォルダごと読めないときは、行方不明にしないこと。"""
    _make(radio / "A_20261224010000.m4a", "伊藤百花")
    scan()
    radio.rename(radio.with_name("disconnected"))
    result = scan()
    assert result.missing == 0 and result.unreadable_folders
    assert len(_list(client)) == 1


def test_broken_file_is_reported(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """壊れたファイルがあっても止まらず、メンテナンスに出ること。"""
    (radio / "壊れた_20260101000000.m4a").write_bytes(b"broken")
    _make(radio / "A_20261224010000.m4a", "伊藤百花")
    result = scan()
    assert (result.added, result.errors) == (1, 1)
    assert scan().errors == 1
    assert len(client.get("/api/problems").json["errors"]) == 1


def test_people_merge_split_and_hide(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """名寄せと非表示が、再スキャンしても維持されること。"""
    for day, artist in enumerate(["伊藤百花", "伊藤　百花", "伊藤百花（AKB48）", "いともも"], 1):
        _make(radio / f"A_2026120{day}010000.m4a", artist, 400 + day)
    scan()

    def _people() -> dict[str, dict]:
        return {p["name"]: p for p in client.get("/api/people").json["people"]}

    people = _people()
    assert {name: len(p["aliases"]) for name, p in people.items()} == {
        "伊藤百花": 3, "AKB48": 1, "いともも": 1,
    }
    body = {"targetId": people["伊藤百花"]["id"], "sourceIds": [people["いともも"]["id"]]}
    assert client.post("/api/people/merge", json=body, headers=_WRITE).status_code == 200
    scan()
    assert len(_people()) == 2
    client.post("/api/people/split", json={"raw": "いともも"}, headers=_WRITE)
    scan()
    assert len(_people()) == 3

    body = {"name": "AKB48", "hidden": True}
    client.put(f"/api/people/{people['AKB48']['id']}", json=body, headers=_WRITE)
    scan()
    assert all(p["name"] != "AKB48" for r in _list(client) for p in r["performers"])
    assert _people()["AKB48"]["hidden"] is True


def test_playback_status(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """未聴→途中→聴取済みと進み、一括変更と速度の記憶ができること。"""
    _make(radio / "A_20261224010000.m4a", "伊藤百花")
    scan()
    url = f"/api/recordings/{_list(client)[0]['id']}"

    def _save(position: float) -> dict:
        return client.put(f"{url}/playback", json={"position": position}, headers=_WRITE).json

    assert _save(2)["status"] == "unheard"
    assert _save(50.5) == {"status": "partial", "position": 50.5}
    assert _save(98) == {"status": "heard", "position": 0}
    body = {"ids": [_list(client)[0]["id"]], "status": "unheard"}
    client.put("/api/recordings/status", json=body, headers=_WRITE)
    assert _list(client)[0]["status"] == "unheard"

    client.put("/api/speeds", json={"programKey": "a", "speed": 1.5}, headers=_WRITE)
    assert client.get("/api/recordings").json["speeds"] == {"a": 1.5}
    partial = client.get(f"{url}/audio", headers={"Range": "bytes=100-199"})
    assert partial.status_code == 206 and len(partial.data) == 100


def test_duplicates(radio: Path, scan: Callable[[], ScanResult], client: FlaskClient) -> None:
    """通常録音とタイムフリーで録った同じ回を、重複候補にすること。"""
    _make(radio / "A_20261204225946.m4a", "x", 500)
    _make(radio / "[文化放送]A(TimeFree)_20261204230000.m4a", "x", 600)
    _make(radio / "A_20261211225946.m4a", "x", 700)
    scan()
    assert len(client.get("/api/problems").json["duplicates"]) == 2


def test_outside_access_is_rejected(client: FlaskClient) -> None:
    """別サイトからの操作を拒否すること。"""
    assert client.get("/api/recordings", headers={"Host": "evil.example"}).status_code == 403
    assert client.post("/api/scan", json={}).status_code == 403


def test_volume_does_not_erase_folders(client: FlaskClient, radio: Path) -> None:
    """音量を保存しても、対象フォルダの設定が残ること。"""
    client.put("/api/settings", json={"roots": [str(radio)]}, headers=_WRITE)
    client.put("/api/volume", json={"volume": 0.4}, headers=_WRITE)
    assert client.get("/api/settings").json == {"roots": [str(radio)], "volume": 0.4}


def test_added_performer_is_kept_after_scan(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """手動で追加した出演者が再スキャンで消えず、1つずつ消せること。"""
    _make(radio / "A_20261224010000.m4a", "伊藤百花", 500)
    target = _make(radio / "A_20261217010000.m4a", "苺ひな", 600)
    scan()
    recording_id = next(r["id"] for r in _list(client) if r["performers"][0]["name"] == "苺ひな")
    main = next(p for p in client.get("/api/people").json["people"] if p["name"] == "伊藤百花")
    renamed = {"name": "いとうももか", "hidden": False}
    client.put(f"/api/people/{main['id']}", json=renamed, headers=_WRITE)

    def _added() -> dict[str, int]:
        recording = next(r for r in _list(client) if r["id"] == recording_id)
        return {p["name"]: p["id"] for p in recording["performers"] if p["isGuest"]}

    url = f"/api/recordings/{recording_id}/guests"
    client.post(url, json={"name": "いとうももか、山田花子（SKE48）"}, headers=_WRITE)
    client.post(url, json={"name": "苺ひな"}, headers=_WRITE)
    assert list(_added()) == ["いとうももか", "山田花子", "SKE48"]
    # 変更後の表示名で入力しても、別人として増えないこと
    assert _added()["いとうももか"] == main["id"]
    target.touch()
    assert scan().updated == 1
    assert len(_added()) == 3

    client.post(f"{url}/remove", json={"personId": _added()["SKE48"]}, headers=_WRITE)
    assert list(_added()) == ["いとうももか", "山田花子"]
    assert client.post(url, json={"name": " "}, headers=_WRITE).status_code == 400


def test_missing_can_be_forgotten(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """見つからない録音だけを、履歴や追加した出演者ごと消せること。"""
    gone = _make(radio / "A_20261224010000.m4a", "伊藤百花", 500)
    kept = _make(radio / "A_20261217010000.m4a", "苺ひな", 600)
    scan()
    ids = [r["id"] for r in _list(client)]
    for recording_id in ids:
        url = f"/api/recordings/{recording_id}"
        client.post(f"{url}/guests", json={"name": "山田花子"}, headers=_WRITE)
        client.put(f"{url}/playback", json={"position": 42}, headers=_WRITE)
    gone.unlink()
    assert scan().missing == 1

    url = "/api/problems/missing/forget"
    assert client.post(url, json={"ids": ids}, headers=_WRITE).status_code == 200
    assert client.get("/api/problems").json["missing"] == []
    assert [r["position"] for r in _list(client)] == [42]
    assert kept.exists()
    assert scan().missing == 0


def test_credit_can_be_corrected(
    radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """区切り方の手直しが、同じ表記の今後の録音にも効き、元に戻せること。"""
    _make(radio / "A_20261224010000.m4a", "ゲスト：苺ひな 小関舞", 500)
    scan()

    def _names() -> list[list[str]]:
        return [[p["name"] for p in r["performers"]] for r in _list(client)]

    assert _names() == [["苺ひな 小関舞"]]
    recording_id = _list(client)[0]["id"]
    client.put(f"/api/recordings/{recording_id}/playback", json={"position": 42}, headers=_WRITE)

    text = client.get("/api/credits").json["credits"][0]["text"]
    assert text == "苺ひな 小関舞"
    body = {"text": text, "names": "苺ひな、小関舞"}
    assert client.put("/api/credits", json=body, headers=_WRITE).status_code == 200
    assert _names() == [["苺ひな", "小関舞"]]

    _make(radio / "A_20261231010000.m4a", "苺ひな 小関舞", 600)
    scan()
    assert _names() == [["苺ひな", "小関舞"]] * 2
    entry = client.get("/api/credits").json["credits"][0]
    assert (entry["count"], entry["corrected"]) == (2, True)

    client.post("/api/credits/reset", json={"text": text}, headers=_WRITE)
    assert _names() == [["苺ひな 小関舞"]] * 2
    assert sorted(r["position"] for r in _list(client)) == [0, 42]
    empty = {"text": text, "names": "、"}
    assert client.put("/api/credits", json=empty, headers=_WRITE).status_code == 400


def test_previous_version_is_read_again(
    tmp_path: Path, radio: Path, scan: Callable[[], ScanResult], client: FlaskClient
) -> None:
    """原文を保存していない版のDBでも、出演者を失わずに自動で読み直すこと。"""
    _make(radio / "A_20261224010000.m4a", "伊藤百花 花田藍衣")
    scan()
    connection = connect(tmp_path / "db.sqlite3")
    connection.execute("DROP TABLE artist_tags")
    connection.commit()
    connection.close()
    assert len(_list(client)[0]["performers"]) == 2
    assert scan().updated == 1
    assert scan().unchanged == 1
    assert len(_list(client)[0]["performers"]) == 2

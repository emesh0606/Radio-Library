"""録音一覧・再生・視聴状態のAPI。"""

import math
import subprocess
import sys
from pathlib import Path

from flask import Blueprint, Response, abort, jsonify, send_file

from api import AppContext
from api.helpers import open_db, read_field, read_list
from core.library import LibraryRepository
from core.people import PeopleRepository
from core.performers import split_typed_names, to_performers


def create_library_routes(context: AppContext) -> Blueprint:
    """ライブラリ関連のAPIを作る。

    Args:
        context: 共有の部品

    Returns:
        登録用のBlueprint
    """
    routes = Blueprint("library", __name__, url_prefix="/api")

    @routes.get("/recordings")
    def list_recordings() -> Response:
        """録音一覧と、番組ごとの再生速度を返す。"""
        with open_db(context.db_path) as connection:
            library = LibraryRepository(connection)
            return jsonify(recordings=library.list_recordings(), speeds=library.list_speeds())

    @routes.get("/recordings/<int:recording_id>/audio")
    def audio(recording_id: int) -> Response:
        """音声を返す。conditional=Trueで、途中の位置からの読み込みに対応する。"""
        path = _find_file(context, recording_id)
        return send_file(path, mimetype="audio/mp4", conditional=True)

    @routes.post("/recordings/<int:recording_id>/reveal")
    def reveal(recording_id: int) -> Response:
        """録音ファイルをエクスプローラーで表示する。"""
        path = _find_file(context, recording_id)
        if sys.platform == "win32":
            # explorerは独自の書式で引数を読むため、リストではなく文字列で渡す
            subprocess.Popen(f'explorer /select,"{path}"')
        else:
            subprocess.Popen(["xdg-open", str(path.parent)])
        return jsonify(ok=True)

    @routes.put("/recordings/<int:recording_id>/playback")
    def save_position(recording_id: int) -> Response:
        """再生位置を保存する。"""
        position = read_field("position", float)
        if not math.isfinite(position) or position < 0:
            abort(400, "再生位置が正しくありません")
        with open_db(context.db_path) as connection:
            saved = LibraryRepository(connection).save_position(recording_id, position)
        return jsonify(saved or abort(404))

    @routes.put("/recordings/status")
    def set_status() -> Response:
        """選んだ録音の視聴状態をまとめて変える。"""
        status = read_field("status", str)
        if status not in {"unheard", "heard"}:
            abort(400, "視聴状態が正しくありません")
        with open_db(context.db_path) as connection:
            LibraryRepository(connection).set_status(read_list("ids", int), status)
        return jsonify(ok=True)

    @routes.post("/recordings/<int:recording_id>/guests")
    def add_guests(recording_id: int) -> Response:
        """ゲストを追加する。複数人をまとめて入力することもできる。"""
        performers = to_performers(split_typed_names(read_field("name", str)))
        if not performers:
            abort(400, "名前を入力してください")
        with open_db(context.db_path) as connection:
            if LibraryRepository(connection).get_path(recording_id) is None:
                abort(404, "録音が見つかりません")
            PeopleRepository(connection).add_guests(recording_id, performers)
        return jsonify(ok=True)

    @routes.post("/recordings/<int:recording_id>/guests/remove")
    def remove_guest(recording_id: int) -> Response:
        """手動で追加したゲストを取り消す。"""
        with open_db(context.db_path) as connection:
            PeopleRepository(connection).remove_guest(recording_id, read_field("personId", int))
        return jsonify(ok=True)

    @routes.put("/speeds")
    def save_speed() -> Response:
        """番組ごとの再生速度を保存する。"""
        speed = read_field("speed", float)
        if not 0.5 <= speed <= 3:
            abort(400, "再生速度が正しくありません")
        with open_db(context.db_path) as connection:
            LibraryRepository(connection).save_speed(read_field("programKey", str), speed)
        return jsonify(ok=True)

    return routes


def _find_file(context: AppContext, recording_id: int) -> Path:
    """録音のidから、実在するファイルを探す。

    Args:
        context: 共有の部品
        recording_id: 録音のid

    Returns:
        ファイルのパス。なければ404を返して中断する
    """
    with open_db(context.db_path) as connection:
        path = LibraryRepository(connection).get_path(recording_id)
    if path is None or not Path(path).is_file():
        abort(404, "録音ファイルが見つかりません。再スキャンしてください。")
    return Path(path)

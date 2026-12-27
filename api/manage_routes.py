"""名寄せ・メンテナンス・設定・スキャンのAPI。"""

from pathlib import Path

from flask import Blueprint, Response, abort, jsonify

from api import AppContext
from api.helpers import open_db, read_field, read_list
from core.library import LibraryRepository
from core.people import PeopleRepository


def create_manage_routes(context: AppContext) -> Blueprint:
    """管理画面用のAPIを作る。

    Args:
        context: 共有の部品

    Returns:
        登録用のBlueprint
    """
    routes = Blueprint("manage", __name__, url_prefix="/api")
    _add_people_routes(routes, context)
    _add_scan_routes(routes, context)
    return routes


def _add_people_routes(routes: Blueprint, context: AppContext) -> None:
    """名寄せのAPIを登録する。

    Args:
        routes: 登録先
        context: 共有の部品
    """

    @routes.get("/people")
    def list_people() -> Response:
        """人物の一覧を返す。"""
        with open_db(context.db_path) as connection:
            return jsonify(people=PeopleRepository(connection).list_people())

    @routes.post("/people/merge")
    def merge() -> Response:
        """複数の人物を1人にまとめる。"""
        with open_db(context.db_path) as connection:
            PeopleRepository(connection).merge(
                read_field("targetId", int), read_list("sourceIds", int)
            )
        return jsonify(ok=True)

    @routes.post("/people/split")
    def split() -> Response:
        """1つの表記を別の人物として切り離す。"""
        with open_db(context.db_path) as connection:
            PeopleRepository(connection).split(read_field("raw", str))
        return jsonify(ok=True)

    @routes.put("/people/<int:person_id>")
    def update_person(person_id: int) -> Response:
        """表示名と、タグに出すかどうかを変える。"""
        name = read_field("name", str).strip()
        hidden = read_field("hidden", bool)
        if not name:
            abort(400, "名前を入力してください")
        with open_db(context.db_path) as connection:
            PeopleRepository(connection).update_person(person_id, name, hidden)
        return jsonify(ok=True)


def _add_scan_routes(routes: Blueprint, context: AppContext) -> None:
    """設定・スキャン・メンテナンスのAPIを登録する。

    Args:
        routes: 登録先
        context: 共有の部品
    """

    @routes.get("/problems")
    def list_problems() -> Response:
        """重複候補や、読めないファイルを返す。"""
        with open_db(context.db_path) as connection:
            return jsonify(LibraryRepository(connection).list_problems())

    @routes.get("/scan")
    def scan_status() -> Response:
        """スキャンの進み具合を返す。"""
        return jsonify(context.scan_job.status())

    @routes.post("/scan")
    def start_scan() -> Response:
        """スキャンを始める。"""
        roots = context.settings.load_roots()
        if not roots:
            abort(400, "先に設定画面で対象フォルダを選んでください")
        context.scan_job.start(roots)
        return jsonify(context.scan_job.status())

    @routes.get("/settings")
    def get_settings() -> Response:
        """設定を返す。"""
        return jsonify(
            roots=context.settings.load_roots(), volume=context.settings.load_volume()
        )

    @routes.put("/settings")
    def save_settings() -> Response:
        """対象フォルダを保存する。"""
        roots = list(dict.fromkeys(read_list("roots", str)))
        # 保存済みのフォルダは、外付けドライブを外していても残せるようにする
        added = set(roots) - set(context.settings.load_roots())
        for root in added:
            if not Path(root).is_absolute() or not Path(root).is_dir():
                abort(400, f"フォルダが見つかりません: {root}")
        context.settings.save_roots(roots)
        return jsonify(roots=roots)

    @routes.put("/volume")
    def save_volume() -> Response:
        """音量を保存する。"""
        volume = read_field("volume", float)
        if not 0 <= volume <= 1:
            abort(400, "音量が正しくありません")
        context.settings.save_volume(volume)
        return jsonify(ok=True)

"""画面とcoreをつなぐFlaskの層。"""

from dataclasses import dataclass
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request
from werkzeug.exceptions import HTTPException

from core.scan_job import ScanJob
from core.settings import SettingsStore

_ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


@dataclass(frozen=True)
class AppContext:
    """APIが使う共有の部品。"""

    db_path: Path
    settings: SettingsStore
    scan_job: ScanJob
    static_dir: Path


def create_app(context: AppContext) -> Flask:
    """Flaskアプリを組み立てる。

    Args:
        context: 共有の部品

    Returns:
        設定済みのFlaskアプリ
    """
    # 循環importを避けるため、AppContextの定義後に読み込む
    from api.library_routes import create_library_routes
    from api.manage_routes import create_manage_routes

    app = Flask(__name__, static_folder=None)
    app.before_request(_reject_outside_access)
    app.register_error_handler(HTTPException, _to_json_error)
    app.register_blueprint(create_library_routes(context))
    app.register_blueprint(create_manage_routes(context))
    _add_frontend_routes(app, context.static_dir)
    return app


def _reject_outside_access() -> None:
    """ブラウザで開いた別のサイトから、このアプリを操作されるのを防ぐ。"""
    if request.host.rsplit(":", 1)[0] not in _ALLOWED_HOSTS:
        abort(403)
    if request.method in {"POST", "PUT"} and request.headers.get("X-Radio-Library") != "1":
        abort(403)


def _to_json_error(error: HTTPException) -> tuple[Response, int]:
    """画面で表示しやすいよう、エラーをJSONで返す。

    Args:
        error: 発生したエラー

    Returns:
        JSONとステータスコード
    """
    return jsonify(error=error.description), error.code or 500


def _add_frontend_routes(app: Flask, static_dir: Path) -> None:
    """ビルド済みの画面を配信する。

    Args:
        app: 登録先
        static_dir: frontend/dist
    """
    from flask import send_from_directory

    @app.get("/")
    @app.get("/<path:name>")
    def frontend(name: str = "index.html") -> Response:
        """画面のファイルを返す。"""
        return send_from_directory(static_dir, name)

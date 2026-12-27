"""ラジオライブラリの起動用ファイル。"""

import argparse
import ctypes
import sys
from contextlib import closing
from pathlib import Path
from threading import Thread

from loguru import logger
from werkzeug.serving import BaseWSGIServer, make_server

from api import AppContext, create_app
from core.db import connect
from core.scan_job import ScanJob
from core.settings import SettingsStore, data_dir

_TITLE = "らじらい -ラジオライブラリー-"
_ICON_PATH = Path(__file__).parent / "assets" / "icon.ico"
_DEV_API_PORT = 5000
_DEV_URL = "http://localhost:5173"
_STATIC_DIR = Path(__file__).parent / "frontend" / "dist"


class _WindowApi:
    """画面のJavaScriptから呼び出せる、Windows側の機能。"""

    def pick_folder(self) -> str | None:
        """フォルダ選択の画面を開く。

        Returns:
            選ばれたフォルダ。取り消された場合はNone
        """
        import webview

        selected = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER)
        return selected[0] if selected else None


def main() -> None:
    """サーバーと画面を起動する。"""
    args = _parse_args()
    home = data_dir()
    home.mkdir(parents=True, exist_ok=True)
    _setup_logging(home)

    db_path = home / "radio.sqlite3"
    with closing(connect(db_path)):
        pass  # 画面が開く前に、表の作成を済ませる

    context = AppContext(
        db_path, SettingsStore(home / "settings.json"), ScanJob(db_path), _STATIC_DIR
    )
    # 通常は空いているポートを自動で選び、他のアプリとの衝突を避ける
    port = _DEV_API_PORT if args.dev or args.no_window else 0
    server = make_server("127.0.0.1", port, create_app(context), threaded=True)

    roots = context.settings.load_roots()
    if roots and not args.no_scan:
        context.scan_job.start(roots)

    api_url = f"http://127.0.0.1:{server.server_port}"
    if args.no_window:
        logger.info("起動しました: {}", api_url)
        server.serve_forever()
    else:
        _open_window(server, _DEV_URL if args.dev else api_url, debug=args.dev)


def _parse_args() -> argparse.Namespace:
    """起動オプションを読み取る。

    Returns:
        起動オプション
    """
    parser = argparse.ArgumentParser(description=_TITLE)
    parser.add_argument("--dev", action="store_true", help="Viteの開発サーバーの画面を表示する")
    parser.add_argument("--no-window", action="store_true", help="画面を開かずAPIだけ動かす")
    parser.add_argument("--no-scan", action="store_true", help="起動時のスキャンを行わない")
    return parser.parse_args()


def _setup_logging(home: Path) -> None:
    """ログの出力先を設定する。

    Args:
        home: ログファイルを置くフォルダ
    """
    logger.remove()
    logger.add(home / "app.log", rotation="1 MB", retention=3, encoding="utf-8")
    # start.batから起動すると、コンソールがなくstderrがNoneになる
    if sys.stderr:
        logger.add(sys.stderr)


def _open_window(server: BaseWSGIServer, url: str, debug: bool) -> None:
    """サーバーを裏側で動かし、画面を開く。閉じるまで戻らない。

    Args:
        server: 起動するサーバー
        url: 表示するURL
        debug: 開発者ツールを使えるようにするか
    """
    # --no-windowのときはpywebviewがなくても動くように、ここで読み込む
    import webview

    _separate_from_python_on_taskbar()
    Thread(target=server.serve_forever, name="api", daemon=True).start()
    webview.create_window(
        _TITLE, url, js_api=_WindowApi(), width=1280, height=800, min_size=(900, 600)
    )
    webview.start(debug=debug, icon=str(_ICON_PATH))


def _separate_from_python_on_taskbar() -> None:
    """タスクバーで、Pythonではなく独立したアプリとして扱われるようにする。

    指定しないとpythonw.exeの仲間とみなされ、Pythonのアイコンが表示される。
    """
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("radio-library")


if __name__ == "__main__":
    main()

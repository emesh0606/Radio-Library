"""PyInstallerの設定。build.batから使う。"""

# Analysis・PYZ・EXE・COLLECTは、PyInstallerが用意する名前なのでimportは要らない
analysis = Analysis(
    ["app.py"],
    # Pythonのコードではないファイルは自動で見つからないため、明示して同梱する
    datas=[
        ("frontend/dist", "frontend/dist"),
        ("assets/icon.ico", "assets"),
        ("core/schema.sql", "core"),
    ],
)

exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    # 1つのexeにまとめると、起動のたびに展開されて遅く、ウイルスの誤検知も増えやすい。
    # そのため、部品を同じフォルダに並べる形にする。
    exclude_binaries=True,
    name="rajirai",
    icon="assets/icon.ico",
    console=False,
)

COLLECT(exe, analysis.binaries, analysis.datas, name="rajirai")

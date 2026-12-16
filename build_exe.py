#!/usr/bin/env python3
"""一键打包为单文件 Windows exe。

用法：
    pip install -r requirements.txt
    pip install pyinstaller
    python build_exe.py

产物：dist/二维码工坊.exe
"""

import subprocess
import sys

CMD = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",
    "--onefile", "--windowed",
    "--name", "二维码工坊",
    "--icon", "app.ico",
    "--add-data", "app_icon.png;.",
    "--collect-submodules", "PyQt6",
    "--collect-all", "qfluentwidgets",
    "--collect-submodules", "darkdetect",
    "--hidden-import", "qr_tool.core",
    "--hidden-import", "qr_tool.templates",
    "--hidden-import", "qr_tool.ui.main_window",
    "main.py",
]

if __name__ == "__main__":
    print("开始打包：" + " ".join(CMD))
    raise SystemExit(subprocess.call(CMD))

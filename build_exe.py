#!/usr/bin/env python3
"""一键打包为单文件 Windows exe（精简体积版）。

用法：
    pip install -r requirements.txt
    pip install pyinstaller
    python build_exe.py

产物：dist/二维码工坊.exe

体积控制要点（相比旧版 97MB）：
1. 不再用 --collect-submodules PyQt6 全量收集，只让 PyInstaller 按实际 import 分析，
   Quick / Qml / Quick3D / Multimedia / Sql / Designer 等大模块不会被拖进来。
2. 在 spec 里二次过滤：
   - opengl32sw.dll（约 20MB，纯 QWidget 界面用不到的软件 OpenGL 兜底）
   - PyQt6/Qt6/translations/*.qm（约 11MB，文件对话框走系统原生实现）
   - 无关 Qt 插件目录（sqldrivers、tls、networkinformation 等）
3. 排除 PIL 的 AVIF 插件（约 8MB 的 _avif 扩展），二维码工具用不到 AVIF。
4. 排除 tkinter / unittest / pydoc / doctest 等未使用的标准库。
5. 排除 _hashlib / ssl 及其附带的 OpenSSL DLL（约 10MB），hashlib 会自动回退内置实现；
   同时排除静态分析误拉进来的 email / urllib / http / ftplib / xml.sax。
6. Qt 图片插件只保留 jpeg / gif / ico / svg，其余（tiff、webp、tga 等）裁掉。
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(ROOT, "二维码工坊.spec")

SPEC = r"""# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = [
    'qr_tool.core',
    'qr_tool.templates',
    'qr_tool.ui.main_window',
] + collect_submodules('darkdetect')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('app_icon.png', '.')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 未使用的标准库
        'tkinter', 'unittest', 'pydoc', 'doctest',
        # 不处理 AVIF 图片，去掉约 8MB 的 _avif 扩展
        'PIL.AvifImagePlugin',
        # 明确排除体积大且本工具用不到的 Qt 模块
        'PyQt6.QtMultimedia', 'PyQt6.QtMultimediaWidgets', 'PyQt6.QtNetwork',
        # 本工具完全离线：ssl/_hashlib 会带入约 10MB 的 OpenSSL DLL，
        # 且 hashlib 在缺少 _hashlib 时会自动回退到内置实现。
        '_hashlib', 'ssl', '_ssl',
        # 静态分析会经由 importlib.metadata / xml.sax 误拉进来的网络与邮件标准库
        'urllib', 'http', 'ftplib', 'email', 'xml.sax',
    ],
    noarchive=False,
    optimize=0,
)


_IMAGE_PLUGINS_KEEP = {'qjpeg.dll', 'qgif.dll', 'qico.dll', 'qsvg.dll'}


def _drop(name: str) -> bool:
    low = name.replace(chr(92), '/').lower()
    if 'opengl32sw' in low or 'd3dcompiler_' in low:
        return True
    if low.endswith('qt6network.dll'):
        return True
    if '/translations/' in low or low.startswith('translations'):
        return True
    if '/imageformats/' in low:
        return low.rsplit('/', 1)[-1] not in _IMAGE_PLUGINS_KEEP
    for part in ('sqldrivers', 'tls', 'networkinformation', 'qmltooling',
                 'designer', 'renderers'):
        if part in low:
            return True
    return False


a.binaries = [x for x in a.binaries if not _drop(x[0])]
a.datas = [x for x in a.datas if not _drop(x[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='二维码工坊',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app.ico'],
)
"""


def main():
    with open(SPEC_PATH, "w", encoding="utf-8") as f:
        f.write(SPEC)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--distpath", os.path.join(ROOT, "dist"),
        "--workpath", os.path.join(ROOT, "build"),
        SPEC_PATH,
    ]
    print("开始打包：" + " ".join(cmd))
    raise SystemExit(subprocess.call(cmd, cwd=ROOT))


if __name__ == "__main__":
    main()

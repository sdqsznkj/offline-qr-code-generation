#!/usr/bin/env python3
"""离线二维码生成工具 —— 程序入口。

运行：  python main.py
"""

import sys

# 允许直接以脚本方式运行（把项目根目录加入路径）
sys.path.insert(0, __file__.rsplit("/", 1)[0] if "/" in __file__ else ".")

from qr_tool.ui.main_window import main

if __name__ == "__main__":
    main()

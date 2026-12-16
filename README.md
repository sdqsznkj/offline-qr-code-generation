# 离线二维码生成工具（Offline QR Studio）

[![GitHub](https://img.shields.io/badge/GitHub-sdqsznkj%2Foffline--qr--code--generation-181717?logo=github)](https://github.com/sdqsznkj/offline-qr-code-generation)
[![Gitee](https://img.shields.io/badge/Gitee-qiaosizhineng%2Foffline--qr--code--generation-C71D23?logo=gitee)](https://gitee.com/qiaosizhineng/offline-qr-code-generation)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-lightgrey.svg)](#下载与安装)

一个完全本地运行的个性化二维码生成工具。界面基于 **PyQt6 + PyQt6-Fluent-Widgets** 构建，编码与渲染由 **qrcode + Pillow** 完成。所有处理都在本机进行，不联网、不上传任何数据。

![软件首页](docs/images/home-light.png)

## 功能特性

| 模块 | 说明 |
| --- | --- |
| 基本设置 | 二维码内容（文本、网址或任意内容）、纠错级别 L / M / Q / H、模块像素、静默边距 |
| 样式 | 模块形状（圆角、方形、圆点、间隙、竖条、横条）、定位点样式（圆角、方形、圆形）、圆角大小 |
| 颜色 | 前景色、背景色、前景渐变（终点色 + 斜向 / 水平 / 垂直 / 径向方向）、透明背景 |
| Logo | 自定义 Logo 图片、大小比例、白色圆角底 |
| 说明文字 | 多行文字、颜色、字号、上方 / 下方位置、加粗、自定义字体 |
| 背景图片 | 自定义背景、高斯模糊、不透明度、压暗 |
| 实时预览 | 右侧常驻预览面板，修改参数即时刷新；支持 PNG / JPG 导出与 1–5 倍放大 |
| 批量导出 | 逐行文本 / CSV·TXT 文件 / 数字编号三种来源，后台生成并打包为 ZIP |
| 样式模板 | 保存、复用、删除样式模板；批量导出时可按行指定模板 |
| 主题与配置 | 浅色 / 深色 / 跟随系统主题；配置支持保存为 JSON、重新加载与重置 |

界面采用顶部导航：**首页 / 样式 / 批量导出 / 关于**。形状、颜色、Logo、说明文字、背景图片集中在同一个可滚动的「样式」页中，右侧预览面板在所有页面常驻可见。

## 批量导出格式

批量导出支持三种内容来源：

- **逐行文本**：每行一个二维码；
- **CSV / TXT 文件**：从文件读取；
- **数字编号**：指定起止编号、前缀、后缀与补零位数。

逐行文本与文件每一行的格式：

```text
内容 [分隔符 文件名] [分隔符 模板名]
```

示例（Tab 分隔）：

```text
https://a.com	甲站点	商务蓝
https://b.com	乙站点
https://c.com
```

- 第一列为二维码内容；第二列可选，作为 ZIP 内图片的文件名；第三列可选，指定该行使用的样式模板。
- 分隔符支持自动识别、Tab、逗号、分号和竖线；也可勾选「首列是文件名」调整列顺序。
- ZIP 内文件命名规则：文件名列 / 序号 / 二维码内容。
- 说明文字模板支持 `{index}`、`{content}`、`{name}`，留空则沿用「样式」页中的全局说明文字。
- 样式模板保存在 `~/.qr_tool/templates.json`，只保存样式配置，不保存二维码内容。

## 下载与安装

### 直接下载可执行文件

| 平台 | 文件 | 大小 | 下载 |
| --- | --- | --- | --- |
| Windows 10/11 (x64) | `QRStudio-v1.0.0-win64.exe`（Gitee 上为 `二维码工坊.exe`） | 约 27 MB | [GitHub Release](https://github.com/sdqsznkj/offline-qr-code-generation/releases/tag/v1.0.0) · [Gitee Release](https://gitee.com/qiaosizhineng/offline-qr-code-generation/releases/tag/v1.0.0) |

单文件程序，无需安装 Python 即可运行。可执行文件未做代码签名，Windows SmartScreen 可能提示「未知发布者」，选择「仍要运行」即可。

SHA256（两个平台的文件内容一致）：

```text
13dae14467c548037807183241fe88446f3ae12ce57abdb81f1179221af2030c
```

### 从源码运行

```bash
git clone https://github.com/sdqsznkj/offline-qr-code-generation.git
cd offline-qr-code-generation
pip install -r requirements.txt
python main.py
```

要求 Python 3.9 及以上（推荐 3.10+）。

### 打包为单文件 exe

在 Windows 上执行：

```bash
pip install pyinstaller
python build_exe.py
```

产物为 `dist/二维码工坊.exe`，单文件约 27 MB。`build_exe.py` 会自动生成 PyInstaller spec，并裁剪未使用的 Qt 模块、插件、翻译文件、OpenSSL 与 AVIF 支持等以减小体积。

## 在代码中使用渲染核心

界面只是壳子，编码与渲染逻辑完全独立，可直接在代码中调用：

```python
from qr_tool.core import QRConfig, save_qr

cfg = QRConfig(
    content="https://example.com",
    module_style="rounded",
    fg_color="#1A1A2E",
    bg_color="#FFFFFF",
    gradient=True,
    gradient_color="#4361EE",
    caption="扫码查看",
    caption_font_size=28,
)
save_qr(cfg, "qrcode.png")
```

批量生成可调用 `qr_tool.core.export_batch_zip()`，详见 `qr_tool/core.py` 中的函数签名与文档注释。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖二维码编码与渲染、定位点对齐、批量内容解析、命名规则与 ZIP 导出等核心逻辑。

## 项目结构

```text
.
├── main.py                     # 程序入口
├── requirements.txt            # 运行依赖
├── build_exe.py                # 单文件 exe 打包脚本
├── app.ico / app_icon.png      # 应用图标
├── qr_tool/
│   ├── core.py                 # 二维码编码、渲染与批量导出核心（纯 Pillow 绘制）
│   ├── templates.py            # 样式模板持久化
│   └── ui/
│       └── main_window.py      # PyQt6 主界面
├── docs/
│   └── images/
│       └── home-light.png      # README 软件首页截图
├── tests/
│   └── test_core.py            # 核心逻辑测试
├── LICENSE
└── README.md
```

## 致谢

本项目的实现离不开以下开源项目，感谢作者与贡献者：

- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)：Qt 6 的 Python 绑定，界面运行基础（GPLv3 / 商业许可）。
- [PyQt6-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)：基于 Qt 的 Fluent Design 组件库，提供现代化界面控件（GPLv3）。
- [qrcode](https://github.com/lincolnloop/python-qrcode)：二维码矩阵编码（BSD 许可）。
- [Pillow](https://github.com/python-pillow/Pillow)：二维码与背景图片的绘制、合成与导出（MIT-CMU 许可）。
- [PyInstaller](https://github.com/pyinstaller/pyinstaller)：将程序打包为单文件 Windows 可执行程序（GPLv2，含打包例外条款）。
- [MirageQR](https://github.com/clover-233/MirageQR)：个性化二维码生成器，本项目的界面风格与交互设计参考了该项目（GPLv3）。

## 许可

本项目原创代码采用 [MIT License](LICENSE) 发布。第三方开源组件的版权归各自作者所有，遵循各自许可证；其中 PyQt6 与 PyQt6-Fluent-Widgets 采用 GPLv3，分发包含这些依赖的可执行文件时，请同时遵守 GPLv3 的相关义务。

# 离线二维码生成工具（Offline QR Studio）

一个完全本地运行、界面美观的二维码生成工具。基于 **PyQt6 + PyQt6-Fluent-Widgets** 构建现代化 Fluent Design 界面，**Pillow + qrcode** 负责渲染，全程离线，不会上传或发送任何数据。

界面采用顶部导航分页布局（首页 / 样式 / 颜色 / Logo / 文字 / 背景 / 关于），支持浅色 / 深色主题切换，在「关于」页或右上角按钮切换。

![软件首页](docs/images/home-light.png)

## 功能

- **基本设置**：任意内容（文字 / 网址）、纠错级别（L/M/Q/H）、模块像素、静默边距
- **样式**：模块形状（圆角 / 方形 / 圆点 / 间隙 / 竖条 / 横条）、定位点样式（圆角 / 方形 / 圆形）、圆角大小
- **颜色**：前景色、背景色、前景渐变（终点色 + 方向：斜向 / 水平 / 垂直 / 径向）、透明背景
- **Logo**：自定义 Logo 图片、大小比例、白色圆角底
- **说明文字**：文字内容（支持多行）、颜色、字号、位置（上 / 下）、加粗、自定义字体
- **背景图片**：自定义背景、高斯模糊、不透明度、压暗
- **样式合并**：形状 / 颜色 / Logo / 文字 / 背景集中在一个可滚动的「样式」页
- **批量导出**：三种内容来源（逐行文本 / CSV·TXT 文件 / 数字编号），一次生成多个二维码打包为 ZIP
  - 每行可写第二列文件名、第三列模板名（如 `https://a.com  甲站点  商务蓝`）
  - 命名规则可选文件名列 / 序号 / 内容；文字支持 `{index}/{content}/{name}` 模板
- **样式模板**：保存当前样式为模板，批量时选用；模板存于 `~/.qr_tool/templates.json`
- **实用**：实时预览、明暗主题、导出 PNG/JPG（可放大 1~5 倍）、配置保存 / 加载

## 安装

```bash
pip install -r requirements.txt
```

要求 Python 3.9 及以上（推荐 3.10+）。

## 运行

```bash
python main.py
```

## 打包为 exe（可选）

```bash
pip install pyinstaller
python build_exe.py
```

产物为 `dist/二维码工坊.exe`（单文件，约 90 MB，无需安装 Python 即可运行）。
打包脚本 `build_exe.py` 已包含图标与 Qt 插件的收集配置。

## 在项目中使用渲染核心

界面只是壳子，渲染逻辑完全独立，可直接在代码里调用：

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

## 测试

```bash
python -m unittest discover -s tests -v
```

## 目录结构

```
.
├── main.py                 # 程序入口
├── requirements.txt        # 依赖
├── qr_tool/
│   ├── core.py             # 二维码编码、渲染与批量导出核心（纯 Pillow）
│   ├── templates.py        # 样式模板持久化
│   └── ui/
│       └── main_window.py  # PyQt6 主界面
├── docs/
│   └── images/
│       └── home-light.png  # README 软件首页截图
└── tests/
    └── test_core.py        # 核心逻辑测试
```

## 许可

MIT License

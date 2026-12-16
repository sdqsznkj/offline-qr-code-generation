"""主界面 —— 基于 PyQt6-Fluent-Widgets 的现代化 Fluent Design 布局。

布局：顶部标题栏 + Fluent Pivot 导航 + 多个设置子页面（QStackedWidget）。
首页集成内容输入、大尺寸实时预览与导出；其余参数按类别分到独立页面。
明暗主题由 qfluentwidgets 统一管理。渲染仍走本地 core.py，全程离线。
"""

from __future__ import annotations

import json
import os
import sys

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPalette, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    FluentIcon as F, Pivot,
    PrimaryPushButton, PushButton, ComboBox, SpinBox, Slider, CheckBox,
    PlainTextEdit, LineEdit, BodyLabel, SubtitleLabel, CaptionLabel,
    TitleLabel, CardWidget, ColorDialog, setTheme, Theme,
    InfoBar, InfoBarPosition, ProgressBar,
)

from ..core import (
    MODULE_STYLES, EYE_STYLES, GRADIENT_DIRECTIONS, QRConfig, BatchItem, render_qr, save_qr,
    parse_text_lines, parse_delimited_file, parse_number_range, export_batch_zip,
)
from ..templates import (
    load_template, save_template, delete_template, template_names,
)

APP_TITLE = "二维码工坊"


class SettingCard(CardWidget):
    """带标题的卡片容器。"""
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.vbox = QVBoxLayout(self)
        self.vbox.setContentsMargins(20, 18, 20, 20)
        self.vbox.setSpacing(14)
        self.vbox.addWidget(SubtitleLabel(title, self))

    def add(self, widget):
        self.vbox.addWidget(widget)
        return widget

    def addLayout(self, layout):
        self.vbox.addLayout(layout)
        return layout


class FieldRow(QWidget):
    """左标签 + 右控件的一行。"""
    def __init__(self, label: str, widget, width: int = 96, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lb = BodyLabel(label, self)
        lb.setFixedWidth(width)
        lb.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(lb)
        lay.addWidget(widget, 1)


class SliderField(QWidget):
    """滑块 + 数值标签。"""
    valueChanged = pyqtSignal(int)

    def __init__(self, minimum, maximum, value, suffix="", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.slider = Slider(Qt.Orientation.Horizontal, self)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.label = CaptionLabel(f"{value}{suffix}", self)
        self.label.setFixedWidth(48)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.label)
        self.suffix = suffix
        self.slider.valueChanged.connect(self._on_value)

    def _on_value(self, v):
        self.label.setText(f"{v}{self.suffix}")
        self.valueChanged.emit(v)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self.slider.setValue(v)


class ColorSwatch(QWidget):
    """可点击的纯色块（用 QWidget 保证 background 生效）。"""
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = "#FFFFFF"
        self.setFixedSize(46, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        self.clicked.emit()

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(self._color))
        p.setPen(QPen(QColor("#8A8F9E"), 1))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 5, 5)
        p.end()


class ColorField(QWidget):
    """颜色块按钮 + HEX 输入框。"""
    colorChanged = pyqtSignal(str)

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.swatch = ColorSwatch(self)
        self.swatch.clicked.connect(self._pick)
        self.hexlabel = LineEdit(self)
        self.hexlabel.setText(color)
        self.hexlabel.setFixedWidth(110)
        self.hexlabel.textChanged.connect(self._on_text)
        lay.addWidget(self.swatch)
        lay.addWidget(self.hexlabel)
        lay.addStretch(1)
        self._color = color
        self.set_color(color)

    def _on_text(self, text):
        c = QColor(text.strip())
        if c.isValid() and c.name() != self._color:
            self._color = c.name()
            self._paint()
            self.colorChanged.emit(self._color)

    def set_color(self, color: str):
        self._color = color
        self.hexlabel.blockSignals(True)
        self.hexlabel.setText(color)
        self.hexlabel.blockSignals(False)
        self._paint()

    def _paint(self):
        self.swatch._color = self._color
        self.swatch.update()

    def color(self) -> str:
        return self._color

    def _pick(self):
        # ColorDialog 继承 MaskDialogBase，其 windowFlags 只有 FramelessWindowHint
        # （不带 Window 位），因此它是嵌在主窗口里的子控件而非独立顶层窗口：
        # 几何坐标必须用父窗口的客户区坐标 rect()，不能用屏幕坐标 frameGeometry()，
        # 否则弹窗会整体向右下偏移并被主窗口右/下边缘裁掉，确定/取消按钮点不到。
        win = self.window()
        dlg = ColorDialog(QColor(self._color), "选择颜色", win)
        dlg.setGeometry(win.rect())
        dlg.raise_()
        if dlg.exec() and dlg.color.isValid():
            self.set_color(dlg.color.name())
            self.colorChanged.emit(self._color)


class BasePage(QWidget):
    """所有设置页的基类，提供统一的改动通知。"""
    TITLE = ""
    DESC = ""

    def __init__(self, key: str, app: "MainWindow"):
        super().__init__()
        self.setObjectName(key)
        self.app = app
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(36, 30, 36, 30)
        self.root.setSpacing(22)
        self.root.addWidget(TitleLabel(self.TITLE, self))
        self.root.addWidget(CaptionLabel(self.DESC, self))

    def notify(self, *_):
        self.app.schedule_preview()

    def sync(self):
        raise NotImplementedError

    def collect(self):
        raise NotImplementedError


class PreviewPanel(QWidget):
    """全局常驻的预览面板：所有页面共享，实时反映当前配置。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        card = SettingCard("实时预览", self)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview = QLabel(self)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(200, 200)
        self.preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card.vbox.addWidget(self.preview, 1)
        row1 = QHBoxLayout()
        self.fmt = ComboBox(self)
        self.fmt.addItems(["PNG 图片", "JPG 图片"])
        self.scale = SpinBox(self)
        self.scale.setRange(1, 5)
        self.scale.setValue(2)
        self.scale.setPrefix("× ")
        row1.addWidget(CaptionLabel("格式", self))
        row1.addWidget(self.fmt, 1)
        row1.addWidget(CaptionLabel("倍数", self))
        row1.addWidget(self.scale)
        row2 = QHBoxLayout()
        self.cfg_btn = PushButton(F.SETTING, "配置", self)
        self.cfg_btn.clicked.connect(self._config_menu)
        self.export_btn = PrimaryPushButton(F.SAVE, "导出图片", self)
        self.export_btn.clicked.connect(self.app.export_image)
        row2.addWidget(self.cfg_btn)
        row2.addWidget(self.export_btn, 1)
        card.addLayout(row1)
        card.addLayout(row2)
        lay.addWidget(card, 1)

    def _config_menu(self):
        from qfluentwidgets import RoundMenu, Action
        menu = RoundMenu(parent=self)
        menu.addAction(Action(F.SAVE, "保存配置…", self, triggered=self.app.save_config))
        menu.addAction(Action(F.ADD, "加载配置…", self, triggered=self.app.load_config))
        menu.addSeparator()
        menu.addAction(Action(F.DELETE, "重置为默认", self, triggered=self.app.reset_config))
        menu.exec(self.cfg_btn.mapToGlobal(self.cfg_btn.rect().bottomLeft()))


class HomePage(BasePage):
    TITLE = "生成二维码"
    DESC = "输入内容，实时预览，一键导出。所有处理都在本机完成。"

    def __init__(self, app):
        super().__init__("homePage", app)
        card = SettingCard("二维码内容")
        self.content = PlainTextEdit(self)
        self.content.setPlaceholderText("输入文字、网址或任意内容，例如 https://example.com")
        self.content.setFixedHeight(96)
        self.content.textChanged.connect(self.notify)
        card.add(self.content)
        self.ec = ComboBox(self)
        self.ec.addItems(["L · 低（7%）", "M · 中（15%）", "Q · 较高（25%）", "H · 最高（30%）"])
        self.ec.setCurrentIndex(1)
        self.ec.currentIndexChanged.connect(self.notify)
        card.add(FieldRow("纠错级别", self.ec))
        self.root.addWidget(card)
        self.root.addStretch(1)

    def sync(self):
        c = self.app.cfg
        self.content.setPlainText(c.content)
        self.ec.setCurrentIndex(["L", "M", "Q", "H"].index(c.ec_level) if c.ec_level in "LMQH" else 1)

    def collect(self):
        c = self.app.cfg
        c.content = self.content.toPlainText()
        c.ec_level = ["L", "M", "Q", "H"][self.ec.currentIndex()]


class StylePage(BasePage):
    TITLE = "样式"
    DESC = "调整模块形状、定位点与圆角，打造独一无二的二维码。"

    def __init__(self, app):
        super().__init__("stylePage", app)
        card = SettingCard("形状与圆角")
        self.module = ComboBox(self)
        self.module.addItems(["圆角", "方形", "圆点", "间隙", "竖条", "横条"])
        self.module.currentIndexChanged.connect(self.notify)
        card.add(FieldRow("模块形状", self.module))
        self.eye = ComboBox(self)
        self.eye.addItems(["圆角", "方形", "圆形"])
        self.eye.currentIndexChanged.connect(self.notify)
        card.add(FieldRow("定位点", self.eye))
        self.radius = SliderField(0, 100, 50, "%", self)
        self.radius.valueChanged.connect(self.notify)
        card.add(FieldRow("圆角大小", self.radius))
        self.root.addWidget(card)

        card2 = SettingCard("尺寸")
        self.box = SpinBox(self)
        self.box.setRange(4, 40)
        self.box.setValue(12)
        self.box.valueChanged.connect(self.notify)
        card2.add(FieldRow("模块像素", self.box))
        self.border = SpinBox(self)
        self.border.setRange(0, 12)
        self.border.setValue(4)
        self.border.valueChanged.connect(self.notify)
        card2.add(FieldRow("静默边距", self.border))
        self.root.addWidget(card2)
        self.root.addStretch(1)

    def sync(self):
        c = self.app.cfg
        self.module.setCurrentIndex(MODULE_STYLES.index(c.module_style) if c.module_style in MODULE_STYLES else 0)
        self.eye.setCurrentIndex(EYE_STYLES.index(c.eye_style) if c.eye_style in EYE_STYLES else 0)
        self.radius.setValue(int(c.corner_radius * 100))
        self.box.setValue(c.box_size)
        self.border.setValue(c.border)

    def collect(self):
        c = self.app.cfg
        c.module_style = MODULE_STYLES[self.module.currentIndex()]
        c.eye_style = EYE_STYLES[self.eye.currentIndex()]
        c.corner_radius = self.radius.value() / 100
        c.box_size = self.box.value()
        c.border = self.border.value()


class ColorPage(BasePage):
    TITLE = "颜色"
    DESC = "自由搭配前景、背景与渐变色。"

    def __init__(self, app):
        super().__init__("colorPage", app)
        card = SettingCard("基础配色")
        self.fg = ColorField("#1A1A2E", self)
        self.fg.colorChanged.connect(self.notify)
        card.add(FieldRow("前景色", self.fg))
        self.bg = ColorField("#FFFFFF", self)
        self.bg.colorChanged.connect(self.notify)
        card.add(FieldRow("背景色", self.bg))
        self.root.addWidget(card)

        card2 = SettingCard("渐变")
        self.gradient = CheckBox("启用前景渐变", self)
        self.gradient.toggled.connect(self.notify)
        card2.add(self.gradient)
        self.gcolor = ColorField("#4361EE", self)
        self.gcolor.colorChanged.connect(self.notify)
        card2.add(FieldRow("渐变终点", self.gcolor))
        self.gdir = ComboBox(self)
        self.gdir.addItems(["斜向", "水平", "垂直", "径向"])
        self.gdir.currentIndexChanged.connect(self.notify)
        card2.add(FieldRow("渐变方向", self.gdir))
        self.transparent = CheckBox("透明背景（导出 PNG 时生效）", self)
        self.transparent.toggled.connect(self.notify)
        card2.add(self.transparent)
        self.root.addWidget(card2)
        self.root.addStretch(1)

    def sync(self):
        c = self.app.cfg
        self.fg.set_color(c.fg_color)
        self.bg.set_color(c.bg_color)
        self.gradient.setChecked(c.gradient)
        self.gcolor.set_color(c.gradient_color)
        self.gdir.setCurrentIndex(GRADIENT_DIRECTIONS.index(c.gradient_direction) if c.gradient_direction in GRADIENT_DIRECTIONS else 0)
        self.transparent.setChecked(c.transparent_bg)

    def collect(self):
        c = self.app.cfg
        c.fg_color = self.fg.color()
        c.bg_color = self.bg.color()
        c.gradient = self.gradient.isChecked()
        c.gradient_color = self.gcolor.color()
        c.gradient_direction = GRADIENT_DIRECTIONS[self.gdir.currentIndex()]
        c.transparent_bg = self.transparent.isChecked()


class LogoPage(BasePage):
    TITLE = "Logo"
    DESC = "在二维码中央放置你的品牌 Logo。"

    def __init__(self, app):
        super().__init__("logoPage", app)
        self.path = ""
        card = SettingCard("Logo 图片")
        row = QHBoxLayout()
        self.path_label = CaptionLabel("未选择图片", self)
        pick = PushButton(F.FOLDER, "选择图片", self)
        pick.clicked.connect(self._pick)
        clear = PushButton(F.DELETE, "清除", self)
        clear.clicked.connect(self._clear)
        row.addWidget(self.path_label, 1)
        row.addWidget(pick)
        row.addWidget(clear)
        card.addLayout(row)
        self.logo_bg = CheckBox("Logo 白色圆角底", self)
        self.logo_bg.setChecked(True)
        self.logo_bg.toggled.connect(self.notify)
        card.add(self.logo_bg)
        self.scale = SliderField(8, 40, 20, "%", self)
        self.scale.valueChanged.connect(self.notify)
        card.add(FieldRow("Logo 大小", self.scale))
        self.root.addWidget(card)
        self.root.addStretch(1)

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Logo 图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.path = path
            self.path_label.setText(os.path.basename(path))
            self.notify()

    def _clear(self):
        self.path = ""
        self.path_label.setText("未选择图片")
        self.notify()

    def sync(self):
        c = self.app.cfg
        self.path = c.logo_path
        self.path_label.setText(os.path.basename(c.logo_path) if c.logo_path else "未选择图片")
        self.logo_bg.setChecked(c.logo_bg)
        self.scale.setValue(int(c.logo_scale * 100))

    def collect(self):
        c = self.app.cfg
        c.logo_path = self.path
        c.logo_bg = self.logo_bg.isChecked()
        c.logo_scale = self.scale.value() / 100


class TextPage(BasePage):
    TITLE = "说明文字"
    DESC = "在二维码上方或下方添加一段说明文字。"

    def __init__(self, app):
        super().__init__("textPage", app)
        self.fontpath = ""
        card = SettingCard("文字内容")
        self.caption = PlainTextEdit(self)
        self.caption.setPlaceholderText("输入说明文字，支持换行")
        self.caption.setFixedHeight(80)
        self.caption.textChanged.connect(self.notify)
        card.add(self.caption)
        self.root.addWidget(card)

        card2 = SettingCard("文字样式")
        self.color = ColorField("#1A1A2E", self)
        self.color.colorChanged.connect(self.notify)
        card2.add(FieldRow("文字颜色", self.color))
        self.size = SpinBox(self)
        self.size.setRange(10, 80)
        self.size.setValue(26)
        self.size.valueChanged.connect(self.notify)
        card2.add(FieldRow("字号", self.size))
        self.pos = ComboBox(self)
        self.pos.addItems(["下方", "上方"])
        self.pos.currentIndexChanged.connect(self.notify)
        card2.add(FieldRow("位置", self.pos))
        self.bold = CheckBox("加粗", self)
        self.bold.toggled.connect(self.notify)
        card2.add(self.bold)
        frow = QHBoxLayout()
        self.font_label = CaptionLabel("系统默认字体", self)
        pick = PushButton(F.FONT, "选择字体", self)
        pick.clicked.connect(self._pickfont)
        frow.addWidget(self.font_label, 1)
        frow.addWidget(pick)
        card2.addLayout(frow)
        self.root.addWidget(card2)
        self.root.addStretch(1)

    def _pickfont(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择字体文件", "", "字体 (*.ttf *.ttc *.otf)")
        if path:
            self.fontpath = path
            self.font_label.setText(os.path.basename(path))
            self.notify()

    def sync(self):
        c = self.app.cfg
        self.caption.setPlainText(c.caption)
        self.color.set_color(c.caption_color)
        self.size.setValue(c.caption_font_size)
        self.pos.setCurrentIndex(1 if c.caption_position == "top" else 0)
        self.bold.setChecked(c.caption_bold)
        self.fontpath = c.caption_font_path
        self.font_label.setText(os.path.basename(c.caption_font_path) if c.caption_font_path else "系统默认字体")

    def collect(self):
        c = self.app.cfg
        c.caption = self.caption.toPlainText()
        c.caption_color = self.color.color()
        c.caption_font_size = self.size.value()
        c.caption_position = "top" if self.pos.currentIndex() == 1 else "bottom"
        c.caption_bold = self.bold.isChecked()
        c.caption_font_path = self.fontpath


class BackgroundPage(BasePage):
    TITLE = "背景图片"
    DESC = "用一张图片作为二维码背景，可调节模糊与明暗。"

    def __init__(self, app):
        super().__init__("backgroundPage", app)
        self.path = ""
        card = SettingCard("背景图片")
        row = QHBoxLayout()
        self.path_label = CaptionLabel("未选择图片", self)
        pick = PushButton(F.FOLDER, "选择图片", self)
        pick.clicked.connect(self._pick)
        clear = PushButton(F.DELETE, "清除", self)
        clear.clicked.connect(self._clear)
        row.addWidget(self.path_label, 1)
        row.addWidget(pick)
        row.addWidget(clear)
        card.addLayout(row)
        self.blur = SliderField(0, 20, 0, "px", self)
        self.blur.valueChanged.connect(self.notify)
        card.add(FieldRow("模糊", self.blur))
        self.opacity = SliderField(10, 100, 100, "%", self)
        self.opacity.valueChanged.connect(self.notify)
        card.add(FieldRow("不透明度", self.opacity))
        self.dim = SliderField(0, 80, 0, "%", self)
        self.dim.valueChanged.connect(self.notify)
        card.add(FieldRow("压暗", self.dim))
        self.root.addWidget(card)
        self.root.addStretch(1)

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择背景图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.path = path
            self.path_label.setText(os.path.basename(path))
            self.notify()

    def _clear(self):
        self.path = ""
        self.path_label.setText("未选择图片")
        self.notify()

    def sync(self):
        c = self.app.cfg
        self.path = c.bg_image_path
        self.path_label.setText(os.path.basename(c.bg_image_path) if c.bg_image_path else "未选择图片")
        self.blur.setValue(int(c.bg_image_blur))
        self.opacity.setValue(int(c.bg_image_opacity * 100))
        self.dim.setValue(int(c.bg_image_dim * 100))

    def collect(self):
        c = self.app.cfg
        c.bg_image_path = self.path
        c.bg_image_blur = float(self.blur.value())
        c.bg_image_opacity = self.opacity.value() / 100
        c.bg_image_dim = self.dim.value() / 100


class AboutPage(BasePage):
    TITLE = "关于"
    DESC = "二维码工坊 · 完全离线的个性化二维码生成工具。"

    def __init__(self, app):
        super().__init__("aboutPage", app)
        card = SettingCard("应用信息")
        card.add(BodyLabel("版本 1.0.0", self))
        card.add(CaptionLabel("基于 PyQt6 + PyQt6-Fluent-Widgets 构建", self))
        card.add(CaptionLabel("二维码渲染由 qrcode + Pillow 完成，全程本地处理。", self))
        self.root.addWidget(card)
        tc = SettingCard("主题")
        self.theme_combo = ComboBox(self)
        self.theme_combo.addItems(["跟随系统", "浅色", "深色"])
        self.theme_combo.currentIndexChanged.connect(self._on_theme)
        tc.add(FieldRow("外观", self.theme_combo))
        self.root.addWidget(tc)
        self.root.addStretch(1)

    def _on_theme(self, idx):
        self.app.set_theme_mode(["auto", "light", "dark"][idx])

    def sync(self):
        self.theme_combo.setCurrentIndex(["auto", "light", "dark"].index(self.app.theme_mode))

    def collect(self):
        pass


class StyleHubPage(BasePage):
    TITLE = "样式设置"
    DESC = "形状、颜色、Logo、文字、背景集中在一页，向下滚动查看全部选项。"

    def __init__(self, app, sections):
        super().__init__("styleHubPage", app)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        for section in sections:
            section.root.setContentsMargins(24, 8, 24, 8)
            section.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
            lay.addWidget(section)
        lay.addStretch(1)
        scroll.setWidget(holder)
        self.root.addWidget(scroll, 1)

    def sync(self):
        pass

    def collect(self):
        pass


class BatchWorker(QThread):
    """后台批量渲染，避免大批量时卡死界面。"""
    progressed = pyqtSignal(int, int, str)
    succeeded = pyqtSignal(dict)
    errored = pyqtSignal(str)

    def __init__(self, cfg, items, path, fmt, scale, name_mode, caption_template, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.items = items
        self.path = path
        self.fmt = fmt
        self.scale = scale
        self.name_mode = name_mode
        self.caption_template = caption_template

    def run(self):
        try:
            result = export_batch_zip(
                self.cfg, self.items, self.path, fmt=self.fmt, scale=self.scale,
                name_mode=self.name_mode, caption_template=self.caption_template,
                template_resolver=load_template,
                progress=lambda i, t, n: self.progressed.emit(i, t, n),
            )
            self.succeeded.emit(result)
        except Exception as e:
            self.errored.emit(str(e))


class BatchPage(BasePage):
    TITLE = "批量导出"
    DESC = "一次生成多个二维码并打包为 ZIP。支持逐行文本、CSV/TXT 文件与数字编号，样式沿用其他页面的设置。"

    SOURCES = ("逐行文本", "CSV / TXT 文件", "数字编号")

    def __init__(self, app):
        super().__init__("batchPage", app)
        self._worker = None

        # --- 来源 ---
        src_card = SettingCard("内容来源")
        self.source = ComboBox(self)
        self.source.addItems(self.SOURCES)
        self.source.currentIndexChanged.connect(self._on_source)
        src_card.add(FieldRow("来源", self.source))
        self.source_stack = QStackedWidget(self)
        self.source_stack.setMinimumHeight(230)
        self.source_stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # 逐行文本
        text_w = QWidget(self)
        text_lay = QVBoxLayout(text_w)
        text_lay.setContentsMargins(0, 0, 0, 0)
        text_lay.setSpacing(10)
        self.text_input = PlainTextEdit(text_w)
        self.text_input.setPlaceholderText(
            "每行一个二维码，可写第二列作为文件名，例如：\n"
            "https://a.com\t甲站点\nhttps://b.com\t乙站点\n裸内容也会正常生成")
        self.text_input.setFixedHeight(170)
        self.text_input.textChanged.connect(self._refresh_count)
        text_lay.addWidget(self.text_input)
        opt = QHBoxLayout()
        self.delimiter = ComboBox(text_w)
        self.delimiter.addItems(["自动识别", "Tab 制表符", "逗号", "分号", "竖线 |"])
        self.delimiter.setToolTip("内容与文件名之间的分隔符")
        self.name_first = CheckBox("首列是文件名", text_w)
        opt.addWidget(CaptionLabel("分隔符", text_w))
        opt.addWidget(self.delimiter)
        opt.addWidget(self.name_first)
        opt.addStretch(1)
        text_lay.addLayout(opt)
        self.source_stack.addWidget(text_w)

        # CSV / TXT 文件
        file_w = QWidget(self)
        file_lay = QHBoxLayout(file_w)
        file_lay.setContentsMargins(0, 0, 0, 0)
        file_lay.setSpacing(10)
        self.file_path = LineEdit(file_w)
        self.file_path.setReadOnly(True)
        self.file_path.setPlaceholderText("尚未选择文件")
        self.file_btn = PushButton(F.FOLDER, "选择文件", file_w)
        self.file_btn.clicked.connect(self._pick_file)
        file_lay.addWidget(self.file_path, 1)
        file_lay.addWidget(self.file_btn)
        self.source_stack.addWidget(file_w)
        self._batch_file = ""

        # 数字编号
        range_w = QWidget(self)
        range_lay = QVBoxLayout(range_w)
        range_lay.setContentsMargins(0, 0, 0, 0)
        range_lay.setSpacing(10)
        row1 = QHBoxLayout()
        self.range_start = SpinBox(range_w)
        self.range_start.setRange(0, 999999)
        self.range_start.setValue(1)
        self.range_end = SpinBox(range_w)
        self.range_end.setRange(0, 999999)
        self.range_end.setValue(50)
        self.range_start.valueChanged.connect(self._refresh_count)
        self.range_end.valueChanged.connect(self._refresh_count)
        row1.addWidget(CaptionLabel("从", range_w))
        row1.addWidget(self.range_start)
        row1.addWidget(CaptionLabel("到", range_w))
        row1.addWidget(self.range_end)
        row1.addStretch(1)
        range_lay.addLayout(row1)
        row2 = QHBoxLayout()
        self.range_prefix = LineEdit(range_w)
        self.range_prefix.setPlaceholderText("前缀，如 NO.")
        self.range_suffix = LineEdit(range_w)
        self.range_suffix.setPlaceholderText("后缀")
        self.range_pad = SpinBox(range_w)
        self.range_pad.setRange(0, 8)
        self.range_pad.setValue(4)
        self.range_pad.setPrefix("补零 ")
        row2.addWidget(self.range_prefix)
        row2.addWidget(self.range_suffix)
        row2.addWidget(self.range_pad)
        range_lay.addLayout(row2)
        self.source_stack.addWidget(range_w)

        src_card.add(self.source_stack)
        self.root.addWidget(src_card)

        # --- 模板 ---
        tpl_card = SettingCard("样式模板")
        self.tpl_combo = ComboBox(tpl_card)
        self.tpl_combo.setToolTip("批量生成时使用的样式模板；每行第三列可再次指定覆盖")
        tpl_card.add(FieldRow("使用模板", self.tpl_combo))
        tpl_btns = QHBoxLayout()
        self.tpl_save = PushButton(F.SAVE, "保存当前样式", tpl_card)
        self.tpl_save.clicked.connect(self._save_template)
        self.tpl_delete = PushButton(F.DELETE, "删除模板", tpl_card)
        self.tpl_delete.clicked.connect(self._delete_template)
        self.tpl_refresh = PushButton(F.SYNC, "刷新", tpl_card)
        self.tpl_refresh.clicked.connect(self._refresh_templates)
        tpl_btns.addWidget(self.tpl_save)
        tpl_btns.addWidget(self.tpl_delete)
        tpl_btns.addWidget(self.tpl_refresh)
        tpl_btns.addStretch(1)
        tpl_card.addLayout(tpl_btns)
        tpl_hint = CaptionLabel(
            "提示：内容每行第三列可写模板名（如 https://a.com\t甲\t商务蓝），为该行单独指定模板。", tpl_card)
        tpl_card.add(tpl_hint)
        self._refresh_templates()
        self.root.addWidget(tpl_card)

        # --- 导出选项 ---
        opt_card = SettingCard("导出选项")
        self.name_mode = ComboBox(opt_card)
        self.name_mode.addItems(["用文件名列", "用序号", "用二维码内容"])
        self.name_mode.setToolTip("ZIP 内每张图片的文件名规则")
        opt_card.add(FieldRow("命名", self.name_mode))
        self.caption_tpl = LineEdit(opt_card)
        self.caption_tpl.setPlaceholderText("可选，例如：编号 {index} · {content}（支持 {index}/{content}/{name}）")
        opt_card.add(FieldRow("文字模板", self.caption_tpl, 96))
        hint = CaptionLabel("留空则沿用「文字」页里设置的说明文字。", opt_card)
        opt_card.add(hint)
        self.root.addWidget(opt_card)

        # --- 执行 ---
        run_card = SettingCard("生成")
        self.count_label = BodyLabel("共 0 个二维码", run_card)
        run_card.add(self.count_label)
        self.progress = ProgressBar(run_card)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        run_card.add(self.progress)
        self.export_btn = PrimaryPushButton(F.DOWNLOAD, "导出 ZIP 压缩包", run_card)
        self.export_btn.clicked.connect(self.export_batch)
        run_card.add(self.export_btn)
        self.root.addWidget(run_card)

        # 内容较多，整体套滚动区，避免卡片被垂直压缩
        holder = QWidget(self)
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(22)
        while self.root.count():
            item = self.root.takeAt(0)
            w = item.widget()
            if w is not None:
                lay.addWidget(w)
            elif item.layout() is not None:
                lay.addLayout(item.layout())
        lay.addStretch(1)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(holder)
        self.root.addWidget(scroll)

        self._refresh_count()

    # ---------- 来源切换 ----------
    def _on_source(self, idx):
        self.source_stack.setCurrentIndex(idx)
        self._refresh_count()

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择批量内容文件", "", "表格 / 文本 (*.csv *.txt);;所有文件 (*.*)")
        if not path:
            return
        self._batch_file = path
        self.file_path.setText(path)
        self._refresh_count()

    # ---------- 模板管理 ----------
    def _refresh_templates(self, keep=""):
        current = keep or self.tpl_combo.currentText()
        self.tpl_combo.blockSignals(True)
        self.tpl_combo.clear()
        self.tpl_combo.addItem("使用当前设置")
        self.tpl_combo.addItems(template_names())
        idx = self.tpl_combo.findText(current)
        self.tpl_combo.setCurrentIndex(max(0, idx))
        self.tpl_combo.blockSignals(False)

    def _save_template(self):
        name, ok = QInputDialog.getText(self.app, "保存样式模板",
                                        "模板名称：", text="我的样式")
        if not ok or not name.strip():
            return
        name = name.strip()
        try:
            save_template(name, self.app._collect_all())
            self._refresh_templates(keep=name)
            InfoBar.success("已保存", f"样式已保存为模板「{name}」", parent=self.app, duration=2500)
        except Exception as e:
            InfoBar.error("保存失败", str(e), parent=self.app, duration=3000)

    def _delete_template(self):
        name = self.tpl_combo.currentText()
        if not name or name == "使用当前设置":
            InfoBar.warning("未选择模板", "请先选择一个要删除的模板", parent=self.app, duration=2000)
            return
        from qfluentwidgets import MessageBox
        box = MessageBox("删除模板", f"确定删除模板「{name}」？此操作不可撤销。", parent=self.app)
        if not box.exec():
            return
        try:
            delete_template(name)
            self._refresh_templates()
            InfoBar.success("已删除", f"模板「{name}」已删除", parent=self.app, duration=2000)
        except Exception as e:
            InfoBar.error("删除失败", str(e), parent=self.app, duration=3000)

    def _delimiter(self):
        return ["auto", "\t", ",", ";", "|"][self.delimiter.currentIndex()]

    def _items(self):
        """解析当前来源，返回 BatchItem 列表。"""
        idx = self.source.currentIndex()
        name_first = self.name_first.isChecked()
        try:
            if idx == 0:
                return parse_text_lines(self.text_input.toPlainText(),
                                        delimiter=self._delimiter(), name_first=name_first)
            if idx == 1:
                if not self._batch_file or not os.path.exists(self._batch_file):
                    return []
                return parse_delimited_file(self._batch_file,
                                            delimiter=self._delimiter(), name_first=name_first)
            return parse_number_range(self.range_start.value(), self.range_end.value(),
                                      prefix=self.range_prefix.text().strip(),
                                      suffix=self.range_suffix.text().strip(),
                                      pad=self.range_pad.value())
        except Exception:
            return []

    def _refresh_count(self, *_):
        n = len(self._items())
        self.count_label.setText(f"共 {n} 个二维码")
        self.export_btn.setEnabled(n > 0)

    # ---------- 导出 ----------
    def export_batch(self):
        if self._worker is not None and self._worker.isRunning():
            InfoBar.warning("请稍候", "上一批任务尚未完成", parent=self.app, duration=2000)
            return
        cfg = self.app._collect_all()
        tpl = self.tpl_combo.currentText()
        if tpl and tpl != "使用当前设置":
            try:
                base = load_template(tpl)
                base.caption = cfg.caption  # 模板只管样式，文字沿用当前设置
                cfg = base
            except Exception as e:
                InfoBar.error("模板加载失败", str(e), parent=self.app, duration=3000)
                return
        items = self._items()
        if not items:
            InfoBar.warning("没有内容", "请先输入或选择要生成的二维码内容", parent=self.app, duration=2500)
            return
        ext = "png" if self.app.preview_panel.fmt.currentIndex() == 0 else "jpg"
        path, _ = QFileDialog.getSaveFileName(self.app, "保存批量 ZIP", "二维码批量.zip", "ZIP 压缩包 (*.zip)")
        if not path:
            return
        if not path.lower().endswith(".zip"):
            path += ".zip"

        self.export_btn.setEnabled(False)
        self.progress.setValue(0)
        mode = ["custom", "index", "content"][self.name_mode.currentIndex()]
        self._worker = BatchWorker(cfg, items, path, ext, self.app.preview_panel.scale.value(),
                                   mode, self.caption_tpl.text(), self.app)
        self._worker.progressed.connect(self._on_progress)
        self._worker.succeeded.connect(lambda r: self._on_done(r, path))
        self._worker.errored.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, done, total, name):
        self.progress.setMaximum(max(1, total))
        self.progress.setValue(done)
        self.count_label.setText(f"正在生成 {done}/{total} · {name}")

    def _on_done(self, result, path):
        self.export_btn.setEnabled(True)
        n = len(self._items())
        self.count_label.setText(f"共 {n} 个二维码")
        failed = result.get("failed", [])
        if failed:
            InfoBar.warning("部分失败",
                            f"成功 {result['ok']}/{result['total']}，失败 {len(failed)} 个\n"
                            f"首个错误：{failed[0]['name']} - {failed[0]['error']}",
                            parent=self.app, duration=5000, position=InfoBarPosition.TOP)
        else:
            InfoBar.success("批量导出完成",
                            f"{result['ok']} 个二维码已打包到 {os.path.basename(path)}",
                            parent=self.app, duration=4000, position=InfoBarPosition.TOP)

    def _on_error(self, message):
        self.export_btn.setEnabled(True)
        n = len(self._items())
        self.count_label.setText(f"共 {n} 个二维码")
        InfoBar.error("批量导出失败", message, parent=self.app, duration=4000,
                      position=InfoBarPosition.TOP)

    def sync(self):
        pass

    def collect(self):
        pass


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # 先固定浅色主题再构建控件，避免 AUTO 模式在控件创建后才切换导致文字色不刷新
        setTheme(Theme.LIGHT)
        self._apply_palette(False)
        self.cfg = QRConfig(content="https://example.com")
        self.theme_mode = "light"
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(200)
        self._preview_timer.timeout.connect(self._do_preview)
        self._last_pixmap = None

        self.setWindowTitle(APP_TITLE)
        self.resize(1280, 860)
        self.setMinimumSize(1040, 700)
        self.initNavigation()
        self._sync_all()
        self._do_preview()

    def initNavigation(self):
        self.home = HomePage(self)
        self.style = StylePage(self)
        self.color = ColorPage(self)
        self.logo = LogoPage(self)
        self.text = TextPage(self)
        self.background = BackgroundPage(self)
        self.style_hub = StyleHubPage(self, [self.style, self.color, self.logo,
                                             self.text, self.background])
        self.batch = BatchPage(self)
        self.about = AboutPage(self)
        # pages 仍是所有含 sync/collect 的子页，保证配置收集完整；
        # stack 里只放 hub（样式合并页），不再单独放 5 个设置页。
        self.pages = [self.home, self.style, self.color, self.logo, self.text,
                      self.background, self.batch, self.about]
        self._routes = ["home", "style", "batch", "about"]

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶部标题栏
        header = QWidget()
        header.setObjectName("header")
        header.setFixedHeight(64)
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(32, 0, 32, 0)
        hlay.addWidget(TitleLabel("二维码工坊", self))
        hlay.addWidget(CaptionLabel("  ·  完全离线的个性化二维码工具", self))
        hlay.addStretch(1)
        self.theme_btn = PushButton(F.BRIGHTNESS, "切换主题", self)
        self.theme_btn.clicked.connect(self._cycle_theme)
        hlay.addWidget(self.theme_btn)
        root.addWidget(header)

        # 顶部 Fluent Pivot 导航
        self.pivot = Pivot(self)
        self.pivot.setObjectName("navPivot")
        for key, page, icon, text in (
            ("home", self.home, F.HOME, "首页"),
            ("style", self.style_hub, F.PALETTE, "样式"),
            ("batch", self.batch, F.DOWNLOAD, "批量导出"),
            ("about", self.about, F.INFO, "关于"),
        ):
            self.pivot.addItem(key, text, icon=icon)
        root.addWidget(self.pivot)

        self.stack = QStackedWidget(self)
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.stack_pages = [self.home, self.style_hub, self.batch, self.about]
        for page in self.stack_pages:
            self.stack.addWidget(page)
        self.pivot.currentItemChanged.connect(self._on_route)

        # 左侧分页 + 右侧全局常驻预览（所有页面共享，实时更新）
        body = QHBoxLayout()
        body.setContentsMargins(24, 20, 24, 24)
        body.setSpacing(20)
        body.addWidget(self.stack, 1)
        self.preview_panel = PreviewPanel(self)
        self.preview_panel.setFixedWidth(400)
        body.addWidget(self.preview_panel)
        root.addLayout(body, 1)

    def _on_route(self, key):
        if key in self._routes:
            self.stack.setCurrentIndex(self._routes.index(key))

    def _cycle_theme(self):
        order = ["auto", "light", "dark"]
        nxt = order[(order.index(self.theme_mode) + 1) % 3]
        self.set_theme_mode(nxt)
        if hasattr(self, "about"):
            self.about.theme_combo.setCurrentIndex(order.index(nxt))

    def _collect_all(self):
        for page in self.pages:
            page.collect()
        return self.cfg

    def _sync_all(self):
        for page in self.pages:
            page.sync()

    def schedule_preview(self, *_):
        self._preview_timer.start()

    def _do_preview(self):
        try:
            cfg = self._collect_all()
            img = render_qr(cfg).convert("RGBA")
            data = img.tobytes("raw", "RGBA")
            qimg = QImage(data, img.width, img.height, img.width * 4,
                          QImage.Format.Format_RGBA8888)
            pix = QPixmap.fromImage(qimg)
            avail = self.preview_panel.preview.size()
            # 用较短边作为正方形上限，避免超宽 label 下图片贴底被裁
            side = max(1, min(avail.width(), avail.height()) - 48)
            target = pix.scaled(side, side,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            self._last_pixmap = target
            self.preview_panel.preview.setPixmap(target)
        except Exception as e:
            InfoBar.error("生成失败", str(e), parent=self, duration=3000,
                          position=InfoBarPosition.TOP)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._last_pixmap is not None:
            self._do_preview()

    def showEvent(self, event):
        super().showEvent(event)
        # show 后控件尺寸才最终确定，延迟一帧重绘预览，避免首次显示被裁切
        QTimer.singleShot(0, self._do_preview)

    def export_image(self):
        cfg = self._collect_all()
        cfg.export_scale = self.preview_panel.scale.value()
        ext = "png" if self.preview_panel.fmt.currentIndex() == 0 else "jpg"
        path, _ = QFileDialog.getSaveFileName(self, "保存二维码", f"二维码.{ext}",
                                              f"{ext.upper()} 图片 (*.{ext})")
        if not path:
            return
        try:
            save_qr(cfg, path)
            InfoBar.success("导出成功", os.path.basename(path), parent=self, duration=2500,
                            position=InfoBarPosition.TOP)
        except Exception as e:
            InfoBar.error("导出失败", str(e), parent=self, duration=3000,
                          position=InfoBarPosition.TOP)

    def save_config(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存配置", "二维码配置.json", "JSON (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._collect_all().to_dict(), f, ensure_ascii=False, indent=2)
        InfoBar.success("已保存", "配置已保存到文件", parent=self, duration=2000)

    def load_config(self):
        path, _ = QFileDialog.getOpenFileName(self, "加载配置", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.cfg = QRConfig.from_dict(data)
            self._sync_all()
            self._do_preview()
            InfoBar.success("已加载", "配置已从文件载入", parent=self, duration=2000)
        except Exception as e:
            InfoBar.error("加载失败", str(e), parent=self, duration=3000)

    def reset_config(self):
        self.cfg = QRConfig()
        self._sync_all()
        self._do_preview()

    def _apply_palette(self, dark: bool):
        """qfluentwidgets 只管理自身控件样式，QWidget 基础调色板需手动同步，
        否则系统深色 + Fluent 浅色会叠加出「深底黑字」。"""
        app = QApplication.instance()
        pal = QPalette()
        if dark:
            pal.setColor(QPalette.ColorRole.Window, QColor("#202020"))
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#F5F5F5"))
            pal.setColor(QPalette.ColorRole.Base, QColor("#2B2B2B"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#F5F5F5"))
        else:
            pal.setColor(QPalette.ColorRole.Window, QColor("#F3F3F3"))
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#1A1A1A"))
            pal.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#1A1A1A"))
        pal.setColor(QPalette.ColorRole.Button, pal.color(QPalette.ColorRole.Window))
        pal.setColor(QPalette.ColorRole.ButtonText, pal.color(QPalette.ColorRole.WindowText))
        app.setPalette(pal)

    def set_theme_mode(self, mode: str):
        self.theme_mode = mode
        if mode == "auto":
            setTheme(Theme.AUTO)
            from qfluentwidgets import isDarkTheme
            self._apply_palette(isDarkTheme())
        elif mode == "light":
            setTheme(Theme.LIGHT)
            self._apply_palette(False)
        else:
            setTheme(Theme.DARK)
            self._apply_palette(True)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

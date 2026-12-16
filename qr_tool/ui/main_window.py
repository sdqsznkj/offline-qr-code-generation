"""主界面。

布局：左侧可滚动的设置面板（卡片式分区），右侧实时预览 + 导出。
所有参数改动即时预览，纯本地渲染。
"""

from __future__ import annotations

import json
import os
import sys

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QSpinBox, QSlider, QVBoxLayout, QWidget, QColorDialog, QSizePolicy,
)

from ..core import (
    MODULE_STYLES, EYE_STYLES, GRADIENT_DIRECTIONS, QRConfig, render_qr, save_qr,
)

APP_TITLE = "二维码工坊  ·  Offline QR Studio"

LIGHT_QSS = """
QWidget { font-family: 'Microsoft YaHei UI','Microsoft YaHei',sans-serif; font-size: 15px; }
QMainWindow, #central { background: #F2F4F9; }
#header { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #4361EE, stop:1 #7209B7);
          border-radius: 14px; }
#headerTitle { color: #FFFFFF; font-size: 20px; font-weight: bold; }
#headerSub { color: #E8E6FF; font-size: 12px; }
#panel { background: #F2F4F9; border: none; }
QFrame.card { background: #FFFFFF; border: 1px solid #E6E9F2; border-radius: 12px; }
QLabel#cardTitle { font-size: 14px; font-weight: bold; color: #22243B; }
QLabel#field { color: #33394D; font-size: 14px; }
QLabel#hint { color: #636B80; font-size: 13px; }
QPlainTextEdit, QComboBox, QSpinBox { background: #FFFFFF; border: 1px solid #BFC6D8;
    border-radius: 7px; padding: 6px 9px; color: #1A1D2B; }
QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #4361EE; }
QComboBox::drop-down { border: none; width: 18px; }
QSpinBox::up-button, QSpinBox::down-button { border: none; background: transparent; }
QSlider::groove:horizontal { height: 6px; background: #E4E7F1; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -5px 0;
    background: #4361EE; border-radius: 8px; }
QCheckBox { color: #3A3F55; spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px;
    border: 1px solid #C9CEDD; background: #FFFFFF; }
QCheckBox::indicator:checked { background: #4361EE; border: 1px solid #4361EE; }
QPushButton { background: #FFFFFF; color: #3A3F55; border: 1px solid #DDE1EC;
    border-radius: 8px; padding: 7px 12px; }
QPushButton:hover { border-color: #4361EE; color: #4361EE; }
QPushButton.primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #4361EE, stop:1 #5A78FF); color: #FFFFFF; border: none; font-weight: bold; }
QPushButton.primary:hover { background: #3555E0; }
QPushButton.colorBtn { border: 1px solid #C9CEDD; border-radius: 7px; }
#previewCard { background: #FFFFFF; border: 1px solid #E6E9F2; border-radius: 12px; }
#previewLabel { background: #FFFFFF; border: none; }
QLabel#previewTitle { font-size: 14px; font-weight: bold; color: #22243B; }
#statusOk { color: #2A9D6E; font-size: 12px; }
QScrollBar:vertical { width: 10px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #C9CEDD; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""

DARK_QSS = """
QWidget { font-family: 'Microsoft YaHei UI','Microsoft YaHei',sans-serif; font-size: 15px; }
QMainWindow, #central { background: #171925; }
#header { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #3A4FB5, stop:1 #6A2C9E);
          border-radius: 14px; }
#headerTitle { color: #FFFFFF; font-size: 20px; font-weight: bold; }
#headerSub { color: #D6D2FF; font-size: 12px; }
#panel { background: #171925; border: none; }
QFrame.card { background: #212535; border: 1px solid #30364C; border-radius: 12px; }
QLabel#cardTitle { font-size: 14px; font-weight: bold; color: #EEF0FA; }
QLabel#field { color: #AFB5CC; font-size: 14px; }
QLabel#hint { color: #9AA1B8; font-size: 13px; }
QPlainTextEdit, QComboBox, QSpinBox { background: #191C2A; border: 1px solid #343A52;
    border-radius: 7px; padding: 5px 8px; color: #EEF0FA; }
QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #6C86FF; }
QComboBox::drop-down { border: none; width: 18px; }
QSpinBox::up-button, QSpinBox::down-button { border: none; background: transparent; }
QSlider::groove:horizontal { height: 6px; background: #343A52; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -5px 0;
    background: #6C86FF; border-radius: 8px; }
QCheckBox { color: #C7CCE0; spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px;
    border: 1px solid #4A516C; background: #191C2A; }
QCheckBox::indicator:checked { background: #6C86FF; border: 1px solid #6C86FF; }
QPushButton { background: #262B3D; color: #D7DBEE; border: 1px solid #343A52;
    border-radius: 8px; padding: 7px 12px; }
QPushButton:hover { border-color: #6C86FF; color: #FFFFFF; }
QPushButton.primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #4361EE, stop:1 #7B2FBF); color: #FFFFFF; border: none; font-weight: bold; }
QPushButton.primary:hover { background: #3555E0; }
QPushButton.colorBtn { border: 1px solid #4A516C; border-radius: 7px; }
#previewCard { background: #FFFFFF; border: 1px solid #30364C; border-radius: 12px; }
#previewLabel { background: #FFFFFF; border: none; }
QLabel#previewTitle { font-size: 14px; font-weight: bold; color: #22243B; }
#statusOk { color: #2A9D6E; font-size: 12px; }
QScrollBar:vertical { width: 10px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #3A415C; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class ColorButton(QPushButton):
    """显示当前颜色、点击弹出取色器的按钮。"""
    colorChanged = pyqtSignal(str)

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.setProperty("class", "colorBtn")
        self._color = color
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(30)
        self.setMinimumWidth(64)
        self.clicked.connect(self._pick)
        self.set_color(color)

    def set_color(self, color: str):
        self._color = color
        self.setStyleSheet(
            f"QPushButton.colorBtn {{ background: {color}; border: 1px solid "
            f"{'#4A516C' if QApplication.instance().property('dark') else '#C9CEDD'}; }}"
        )
        self.colorChanged.emit(color)

    def color(self) -> str:
        return self._color

    def _pick(self):
        c = QColorDialog.getColor(QColor(self._color), self, "选择颜色")
        if c.isValid():
            self.set_color(c.name())


class SliderRow(QWidget):
    """滑块 + 数值标签。"""
    def __init__(self, minimum, maximum, value, suffix="", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.label = QLabel(f"{value}{suffix}")
        self.label.setFixedWidth(44)
        self.label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.suffix = suffix
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.label)
        self.slider.valueChanged.connect(
            lambda v: self.label.setText(f"{v}{self.suffix}")
        )

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self.slider.setValue(v)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = QRConfig(content="https://example.com")
        self.dark = False
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(220)
        self._preview_timer.timeout.connect(self._do_preview)
        self._last_pixmap = None

        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(1080, 740)
        self.resize(1240, 820)
        self._build_ui()
        self.apply_theme()
        self._sync_from_config()
        self._do_preview()

    # ---------- UI 构建 ----------
    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        # 顶部标题栏
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(74)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(22, 0, 22, 0)
        title_box = QVBoxLayout()
        t = QLabel(APP_TITLE)
        t.setObjectName("headerTitle")
        sub = QLabel("完全离线 · 本地渲染 · 支持样式 / 颜色 / Logo / 文字 / 背景")
        sub.setObjectName("headerSub")
        title_box.addWidget(t)
        title_box.addWidget(sub)
        hl.addLayout(title_box, 1)
        self.theme_btn = QPushButton("🌙 深色")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        hl.addWidget(self.theme_btn)
        root.addWidget(header)

        # 主体：左设置 右预览
        body = QHBoxLayout()
        body.setSpacing(14)
        root.addLayout(body, 1)

        left = QScrollArea()
        left.setObjectName("panel")
        left.setWidgetResizable(True)
        left.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.panel_holder = QWidget()
        self.panel_layout = QVBoxLayout(self.panel_holder)
        self.panel_layout.setContentsMargins(2, 2, 8, 2)
        self.panel_layout.setSpacing(12)
        left.setWidget(self.panel_holder)
        left.setMinimumWidth(410)
        left.setMaximumWidth(470)
        body.addWidget(left)

        self._build_panels()

        # 右侧预览
        right = QVBoxLayout()
        right.setSpacing(12)
        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        pc = QVBoxLayout(preview_card)
        pc.setContentsMargins(16, 16, 16, 16)
        pc.setSpacing(12)
        ph = QHBoxLayout()
        lbl = QLabel("实时预览")
        lbl.setObjectName("previewTitle")
        ph.addWidget(lbl, 1)
        self.status = QLabel("● 已就绪")
        self.status.setObjectName("statusOk")
        ph.addWidget(self.status)
        pc.addLayout(ph)
        self.preview = QLabel()
        self.preview.setObjectName("previewLabel")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(360, 360)
        self.preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview.setScaledContents(False)
        pc.addWidget(self.preview, 1)
        right.addWidget(preview_card, 1)

        export_row = QHBoxLayout()
        self.fmt = QComboBox()
        self.fmt.addItems(["PNG", "JPG"])
        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(1, 5)
        self.scale_spin.setValue(1)
        self.scale_spin.setPrefix("× ")
        self.scale_spin.setToolTip("导出放大倍数")
        self.save_btn = QPushButton("💾  导出图片")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.clicked.connect(self.export_image)
        self.cfg_btn = QPushButton("配置")
        self.cfg_btn.clicked.connect(self._config_menu)
        export_row.addWidget(QLabel("格式"))
        export_row.addWidget(self.fmt)
        export_row.addWidget(QLabel("倍数"))
        export_row.addWidget(self.scale_spin)
        export_row.addWidget(self.cfg_btn)
        export_row.addWidget(self.save_btn, 1)
        right.addLayout(export_row)
        body.addLayout(right, 1)

    def _card(self, title: str, accent: str) -> QVBoxLayout:
        frame = QFrame()
        frame.setProperty("class", "card")
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(9)
        t = QLabel(f"<span style='color:{accent};'>▍</span> {title}")
        t.setObjectName("cardTitle")
        outer.addWidget(t)
        inner = QVBoxLayout()
        inner.setSpacing(8)
        outer.addLayout(inner)
        self.panel_layout.addWidget(frame)
        return inner

    def _field_row(self, layout, label: str, widget):
        row = QHBoxLayout()
        row.setSpacing(8)
        lb = QLabel(label)
        lb.setObjectName("field")
        lb.setFixedWidth(78)
        row.addWidget(lb)
        row.addWidget(widget, 1)
        layout.addLayout(row)
        return row

    def _build_panels(self):
        # 基本设置
        g = self._card("基本设置", "#4361EE")
        self.content = QPlainTextEdit()
        self.content.setPlaceholderText("输入文字、网址或任意内容…")
        self.content.setFixedHeight(72)
        g.addWidget(self.content)
        self.ec = QComboBox()
        self.ec.addItems(["L（7%）", "M（15%）", "Q（25%）", "H（30%）"])
        self.ec.setCurrentIndex(1)
        self._field_row(g, "纠错级别", self.ec)
        self.box = QSpinBox(); self.box.setRange(4, 40); self.box.setValue(12)
        self._field_row(g, "模块像素", self.box)
        self.border = QSpinBox(); self.border.setRange(0, 12); self.border.setValue(4)
        self._field_row(g, "静默边距", self.border)

        # 样式
        g = self._card("样式", "#7B2FBF")
        self.module_style = QComboBox()
        self.module_style.addItems(["圆角", "方形", "圆点", "间隙", "竖条", "横条"])
        self._field_row(g, "模块形状", self.module_style)
        self.eye_style = QComboBox()
        self.eye_style.addItems(["圆角", "方形", "圆形"])
        self._field_row(g, "定位点", self.eye_style)
        self.radius = SliderRow(0, 100, 50, "%")
        self._field_row(g, "圆角大小", self.radius)

        # 颜色
        g = self._card("颜色", "#E64980")
        self.fg = ColorButton("#1A1A2E")
        self._field_row(g, "前景色", self.fg)
        self.bg = ColorButton("#FFFFFF")
        self._field_row(g, "背景色", self.bg)
        self.gradient = QCheckBox("启用前景渐变")
        g.addWidget(self.gradient)
        self.grad_color = ColorButton("#4361EE")
        self._field_row(g, "渐变终点", self.grad_color)
        self.grad_dir = QComboBox()
        self.grad_dir.addItems(["斜向", "水平", "垂直", "径向"])
        self._field_row(g, "渐变方向", self.grad_dir)
        self.transparent = QCheckBox("透明背景（导出 PNG 生效）")
        g.addWidget(self.transparent)

        # Logo
        g = self._card("Logo", "#F08C00")
        logo_row = QHBoxLayout()
        self.logo_path = QLabel("未选择")
        self.logo_path.setObjectName("hint")
        pick_logo = QPushButton("选择图片")
        pick_logo.clicked.connect(self.pick_logo)
        clear_logo = QPushButton("清除")
        clear_logo.clicked.connect(lambda: (setattr(self, "_logo", ""), self.logo_path.setText("未选择"), self.schedule_preview()))
        logo_row.addWidget(self.logo_path, 1)
        logo_row.addWidget(pick_logo)
        logo_row.addWidget(clear_logo)
        g.addLayout(logo_row)
        self._logo = ""
        self.logo_scale = SliderRow(8, 40, 20, "%")
        self._field_row(g, "Logo 大小", self.logo_scale)
        self.logo_bg = QCheckBox("Logo 白色圆角底")
        self.logo_bg.setChecked(True)
        g.addWidget(self.logo_bg)

        # 文字
        g = self._card("说明文字", "#0CA678")
        self.caption = QPlainTextEdit()
        self.caption.setPlaceholderText("二维码下方的文字（支持换行）")
        self.caption.setFixedHeight(52)
        g.addWidget(self.caption)
        self.caption_color = ColorButton("#1A1A2E")
        self._field_row(g, "文字颜色", self.caption_color)
        self.caption_size = QSpinBox(); self.caption_size.setRange(10, 80); self.caption_size.setValue(26)
        self._field_row(g, "字号", self.caption_size)
        self.caption_pos = QComboBox(); self.caption_pos.addItems(["下方", "上方"])
        self._field_row(g, "位置", self.caption_pos)
        self.caption_bold = QCheckBox("加粗")
        g.addWidget(self.caption_bold)
        font_row = QHBoxLayout()
        self.font_path = QLabel("系统默认字体")
        self.font_path.setObjectName("hint")
        pick_font = QPushButton("字体")
        pick_font.clicked.connect(self.pick_font)
        font_row.addWidget(self.font_path, 1)
        font_row.addWidget(pick_font)
        g.addLayout(font_row)
        self._font = ""

        # 背景图
        g = self._card("背景图片", "#495057")
        bg_row = QHBoxLayout()
        self.bgimg_path = QLabel("未选择")
        self.bgimg_path.setObjectName("hint")
        pick_bg = QPushButton("选择图片")
        pick_bg.clicked.connect(self.pick_bg)
        clear_bg = QPushButton("清除")
        clear_bg.clicked.connect(lambda: (setattr(self, "_bgimg", ""), self.bgimg_path.setText("未选择"), self.schedule_preview()))
        bg_row.addWidget(self.bgimg_path, 1)
        bg_row.addWidget(pick_bg)
        bg_row.addWidget(clear_bg)
        g.addLayout(bg_row)
        self._bgimg = ""
        self.bg_blur = SliderRow(0, 20, 0, "px")
        self._field_row(g, "模糊", self.bg_blur)
        self.bg_opacity = SliderRow(10, 100, 100, "%")
        self._field_row(g, "不透明度", self.bg_opacity)
        self.bg_dim = SliderRow(0, 80, 0, "%")
        self._field_row(g, "压暗", self.bg_dim)

        # 全局连线：任何改动都触发预览
        for w in (self.content,):
            w.textChanged.connect(self.schedule_preview)
        combos = (self.ec, self.module_style, self.eye_style, self.grad_dir, self.caption_pos)
        for w in combos:
            w.currentIndexChanged.connect(self.schedule_preview)
        spins = (self.box, self.border, self.caption_size,)
        for w in spins:
            w.valueChanged.connect(self.schedule_preview)
        for w in (self.fg, self.bg, self.grad_color, self.caption_color):
            w.colorChanged.connect(self.schedule_preview)
        for w in (self.gradient, self.transparent, self.logo_bg, self.caption_bold):
            w.stateChanged.connect(self.schedule_preview)
        for w in (self.radius, self.logo_scale, self.bg_blur, self.bg_opacity, self.bg_dim):
            w.slider.valueChanged.connect(self.schedule_preview)

    # ---------- 交互 ----------
    def schedule_preview(self, *_):
        self._preview_timer.start()

    def _collect_config(self) -> QRConfig:
        self.cfg.content = self.content.toPlainText()
        self.cfg.ec_level = ["L", "M", "Q", "H"][self.ec.currentIndex()]
        self.cfg.box_size = self.box.value()
        self.cfg.border = self.border.value()
        self.cfg.module_style = MODULE_STYLES[self.module_style.currentIndex()]
        self.cfg.eye_style = EYE_STYLES[self.eye_style.currentIndex()]
        self.cfg.corner_radius = self.radius.value() / 100
        self.cfg.fg_color = self.fg.color()
        self.cfg.bg_color = self.bg.color()
        self.cfg.gradient = self.gradient.isChecked()
        self.cfg.gradient_color = self.grad_color.color()
        self.cfg.gradient_direction = GRADIENT_DIRECTIONS[self.grad_dir.currentIndex()]
        self.cfg.transparent_bg = self.transparent.isChecked()
        self.cfg.logo_path = self._logo
        self.cfg.logo_scale = self.logo_scale.value() / 100
        self.cfg.logo_bg = self.logo_bg.isChecked()
        self.cfg.caption = self.caption.toPlainText()
        self.cfg.caption_color = self.caption_color.color()
        self.cfg.caption_font_size = self.caption_size.value()
        self.cfg.caption_position = "top" if self.caption_pos.currentIndex() == 1 else "bottom"
        self.cfg.caption_bold = self.caption_bold.isChecked()
        self.cfg.caption_font_path = self._font
        self.cfg.bg_image_path = self._bgimg
        self.cfg.bg_image_blur = float(self.bg_blur.value())
        self.cfg.bg_image_opacity = self.bg_opacity.value() / 100
        self.cfg.bg_image_dim = self.bg_dim.value() / 100
        return self.cfg

    def _do_preview(self):
        try:
            cfg = self._collect_config()
            img = render_qr(cfg).convert("RGBA")
            data = img.tobytes("raw", "RGBA")
            qimg = QImage(data, img.width, img.height, img.width * 4,
                          QImage.Format.Format_RGBA8888)
            pix = QPixmap.fromImage(qimg)
            avail = self.preview.size()
            target = pix.scaled(max(1, avail.width() - 8), max(1, avail.height() - 8),
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            self._last_pixmap = target
            self.preview.setPixmap(target)
            self.status.setText("● 预览已更新")
        except Exception as e:
            self.status.setText(f"● 生成失败：{e}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._last_pixmap is not None:
            self._do_preview()

    def export_image(self):
        cfg = self._collect_config()
        cfg.export_scale = self.scale_spin.value()
        ext = "png" if self.fmt.currentIndex() == 0 else "jpg"
        path, _ = QFileDialog.getSaveFileName(
            self, "保存二维码", f"qrcode.{ext}",
            f"{ext.upper()} 图片 (*.{ext})"
        )
        if not path:
            return
        try:
            save_qr(cfg, path)
            self.status.setText(f"● 已导出：{os.path.basename(path)}")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))

    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Logo 图片", "",
                                              "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self._logo = path
            self.logo_path.setText(os.path.basename(path))
            self.schedule_preview()

    def pick_bg(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择背景图片", "",
                                              "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self._bgimg = path
            self.bgimg_path.setText(os.path.basename(path))
            self.schedule_preview()

    def pick_font(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择字体文件", "",
                                              "字体 (*.ttf *.ttc *.otf)")
        if path:
            self._font = path
            self.font_path.setText(os.path.basename(path))
            self.schedule_preview()

    def _config_menu(self):
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.addAction("保存配置…", self.save_config)
        menu.addAction("加载配置…", self.load_config)
        menu.addSeparator()
        menu.addAction("重置为默认", self.reset_config)
        menu.exec(self.cfg_btn.mapToGlobal(self.cfg_btn.rect().bottomLeft()))

    def save_config(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存配置", "qr-config.json", "JSON (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._collect_config().to_dict(), f, ensure_ascii=False, indent=2)
        self.status.setText("● 配置已保存")

    def load_config(self):
        path, _ = QFileDialog.getOpenFileName(self, "加载配置", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = QRConfig.from_dict(data)
            self.cfg = cfg
            self._sync_from_config()
            self._do_preview()
            self.status.setText("● 配置已加载")
        except Exception as e:
            QMessageBox.warning(self, "加载失败", str(e))

    def reset_config(self):
        self.cfg = QRConfig()
        self._sync_from_config()
        self._do_preview()

    def _sync_from_config(self):
        c = self.cfg
        self.content.setPlainText(c.content)
        self.ec.setCurrentIndex(["L", "M", "Q", "H"].index(c.ec_level) if c.ec_level in "LMQH" else 1)
        self.box.setValue(c.box_size)
        self.border.setValue(c.border)
        self.module_style.setCurrentIndex(MODULE_STYLES.index(c.module_style) if c.module_style in MODULE_STYLES else 0)
        self.eye_style.setCurrentIndex(EYE_STYLES.index(c.eye_style) if c.eye_style in EYE_STYLES else 0)
        self.radius.setValue(int(c.corner_radius * 100))
        self.fg.set_color(c.fg_color)
        self.bg.set_color(c.bg_color)
        self.gradient.setChecked(c.gradient)
        self.grad_color.set_color(c.gradient_color)
        self.grad_dir.setCurrentIndex(GRADIENT_DIRECTIONS.index(c.gradient_direction) if c.gradient_direction in GRADIENT_DIRECTIONS else 0)
        self.transparent.setChecked(c.transparent_bg)
        self._logo = c.logo_path
        self.logo_path.setText(os.path.basename(c.logo_path) if c.logo_path else "未选择")
        self.logo_scale.setValue(int(c.logo_scale * 100))
        self.logo_bg.setChecked(c.logo_bg)
        self.caption.setPlainText(c.caption)
        self.caption_color.set_color(c.caption_color)
        self.caption_size.setValue(c.caption_font_size)
        self.caption_pos.setCurrentIndex(1 if c.caption_position == "top" else 0)
        self.caption_bold.setChecked(c.caption_bold)
        self._font = c.caption_font_path
        self.font_path.setText(os.path.basename(c.caption_font_path) if c.caption_font_path else "系统默认字体")
        self._bgimg = c.bg_image_path
        self.bgimg_path.setText(os.path.basename(c.bg_image_path) if c.bg_image_path else "未选择")
        self.bg_blur.setValue(int(c.bg_image_blur))
        self.bg_opacity.setValue(int(c.bg_image_opacity * 100))
        self.bg_dim.setValue(int(c.bg_image_dim * 100))

    # ---------- 主题 ----------
    def apply_theme(self):
        app = QApplication.instance()
        app.setProperty("dark", self.dark)
        app.setStyleSheet(DARK_QSS if self.dark else LIGHT_QSS)
        self.theme_btn.setText("☀️ 浅色" if self.dark else "🌙 深色")

    def toggle_theme(self):
        self.dark = not self.dark
        self.apply_theme()
        # 颜色按钮边框随主题刷新
        for btn in (self.fg, self.bg, self.grad_color, self.caption_color):
            btn.set_color(btn.color())


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Offline QR Studio")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

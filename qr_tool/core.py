"""二维码生成与渲染核心。

设计要点：
- 用 qrcode 库只负责「编码」，拿到 0/1 矩阵，渲染完全自己用 Pillow 做。
- 这样模块形状、定位点、渐变、logo、背景图、说明文字都能精细控制。
- 全程离线，无任何网络请求。
"""

from __future__ import annotations

import csv
import io
import math
import os
import re
import zipfile
from dataclasses import asdict, dataclass, field, replace
from typing import Callable, Dict, List, Optional, Tuple

import qrcode
from qrcode.constants import ERROR_CORRECT_H, ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EC_LEVELS = {
    "L": ERROR_CORRECT_L,
    "M": ERROR_CORRECT_M,
    "Q": ERROR_CORRECT_Q,
    "H": ERROR_CORRECT_H,
}

MODULE_STYLES = ("square", "rounded", "circle", "gapped", "vertical", "horizontal")
EYE_STYLES = ("square", "rounded", "circle")
GRADIENT_DIRECTIONS = ("horizontal", "vertical", "diagonal", "radial")


@dataclass
class QRConfig:
    """二维码的全部可配置项。"""

    # 基本
    content: str = ""
    ec_level: str = "M"            # L / M / Q / H
    box_size: int = 12             # 每个模块的像素边长
    border: int = 4                # 静默区（模块数）
    version: int = 0               # 0 = 自动

    # 模块 / 定位点样式
    module_style: str = "rounded"
    eye_style: str = "rounded"
    corner_radius: float = 0.5     # 圆角比例 0~1（相对模块尺寸）

    # 颜色
    fg_color: str = "#1A1A2E"
    bg_color: str = "#FFFFFF"
    gradient: bool = False
    gradient_color: str = "#4361EE"
    gradient_direction: str = "diagonal"
    transparent_bg: bool = False

    # Logo
    logo_path: str = ""
    logo_scale: float = 0.20       # 相对二维码宽度的比例
    logo_bg: bool = True           # logo 下方加白色圆角底
    logo_bg_color: str = "#FFFFFF"
    logo_padding: int = 8          # logo 底白底的额外内边距(px)

    # 说明文字
    caption: str = ""
    caption_font_size: int = 26
    caption_color: str = "#1A1A2E"
    caption_font_path: str = ""
    caption_bold: bool = False
    caption_position: str = "bottom"   # top / bottom
    caption_spacing: int = 16          # 文字与二维码间距(px)

    # 背景图
    bg_image_path: str = ""
    bg_image_blur: float = 0.0         # 高斯模糊半径
    bg_image_opacity: float = 1.0      # 背景图不透明度 0~1
    bg_image_dim: float = 0.0          # 额外压暗 0~1，方便浅色文字

    # 输出
    export_scale: int = 1          # 导出放大倍数

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "QRConfig":
        allowed = cls().to_dict().keys()
        return cls(**{k: v for k, v in data.items() if k in allowed})


def _hex_to_rgb(value: str) -> Tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _resolve(hex_or_name: str) -> Tuple[int, int, int]:
    """支持 #RRGGBB 与常见颜色名。"""
    try:
        return _hex_to_rgb(hex_or_name)
    except Exception:
        pass
    named = {
        "black": (0, 0, 0), "white": (255, 255, 255), "red": (220, 38, 38),
        "green": (22, 163, 74), "blue": (37, 99, 235), "transparent": (255, 255, 255),
    }
    return named.get(str(hex_or_name).lower(), (0, 0, 0))


def _load_font(path: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if path and os.path.exists(path):
        candidates.append(path)
    if os.name == "nt":
        windir = os.environ.get("WINDIR", "C:/Windows")
        candidates += [
            os.path.join(windir, "Fonts", "msyhbd.ttc" if bold else "msyh.ttc"),
            os.path.join(windir, "Fonts", "simhei.ttf"),
            os.path.join(windir, "Fonts", "arialbd.ttf" if bold else "arial.ttf"),
        ]
    else:
        candidates += [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold
            else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                continue
    return ImageFont.load_default()


def build_matrix(config: QRConfig) -> List[List[bool]]:
    """根据配置生成二维码布尔矩阵。"""
    content = config.content or " "
    qr = qrcode.QRCode(
        version=config.version or None,
        error_correction=EC_LEVELS.get(config.ec_level, ERROR_CORRECT_M),
        box_size=1,
        border=config.border,
    )
    qr.add_data(content)
    qr.make(fit=True)
    return qr.get_matrix()


def _draw_rounded(draw: ImageDraw.ImageDraw, box, radius: float, fill) -> None:
    x0, y0, x1, y1 = box
    if radius <= 0:
        draw.rectangle([x0, y0, x1, y1], fill=fill)
    else:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=max(1, int(radius)), fill=fill)


def _draw_module_mask(draw: ImageDraw.ImageDraw, matrix: List[List[bool]], config: QRConfig,
                      origin: int, box: int) -> None:
    """把数据模块画到 L 掩码上（255 = 前景）。"""
    n = len(matrix)
    r = config.corner_radius
    b = config.border
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if not dark:
                continue
            # get_matrix() 含 border 静默区，真正的定位点在静默区之后。
            # 这三个 7x7 区域交给 _draw_eye_mask 统一绘制，避免与 qrcode 自带定位点叠加成两套。
            if ((b <= x < b + 7 and b <= y < b + 7) or
                    (n - b - 7 <= x < n - b and b <= y < b + 7) or
                    (b <= x < b + 7 and n - b - 7 <= y < n - b)):
                continue
            px = origin + x * box
            py = origin + y * box
            x1, y1 = px + box - 1, py + box - 1
            style = config.module_style
            if style == "circle":
                draw.ellipse([px, py, x1, y1], fill=255)
            elif style == "rounded":
                _draw_rounded(draw, [px, py, x1, y1], box * r, 255)
            elif style == "gapped":
                gap = max(1, int(box * 0.14))
                _draw_rounded(draw, [px + gap, py + gap, x1 - gap, y1 - gap],
                              max(1, box * r * 0.7), 255)
            elif style == "vertical":
                w = max(1, int(box * 0.34))
                draw.rounded_rectangle([px + (box - w) // 2, py, px + (box + w) // 2, y1],
                                       radius=w / 2, fill=255)
            elif style == "horizontal":
                h = max(1, int(box * 0.34))
                draw.rounded_rectangle([px, py + (box - h) // 2, x1, py + (box + h) // 2],
                                       radius=h / 2, fill=255)
            else:  # square
                draw.rectangle([px, py, x1, y1], fill=255)


def _draw_eye_mask(draw: ImageDraw.ImageDraw, matrix: List[List[bool]], config: QRConfig,
                   origin: int, box: int) -> None:
    """绘制三个定位点（ finder pattern ），支持方形/圆角/圆形。"""
    n = len(matrix)
    b = config.border
    # 定位点位于静默区内侧，坐标必须加上 border 偏移
    corners = [(b, b), (n - b - 7, b), (b, n - b - 7)]
    style = config.eye_style
    for cx, cy in corners:
        x0 = origin + cx * box
        y0 = origin + cy * box
        outer = 7 * box - 1
        x1, y1 = x0 + outer, y0 + outer

        def shape(b, fill):
            if style == "circle":
                draw.ellipse(b, fill=fill)
            elif style == "rounded":
                _draw_rounded(draw, b, 7 * box * 0.28, fill)
            else:
                draw.rectangle(b, fill=fill)

        # 外圈
        shape([x0, y0, x1, y1], 255)
        # 内圈挖空（白色环）
        ib = box
        inner_box = [x0 + ib, y0 + ib, x1 - ib, y1 - ib]
        if style == "circle":
            draw.ellipse(inner_box, fill=0)
        elif style == "rounded":
            _draw_rounded(draw, inner_box, 5 * box * 0.25, 0)
        else:
            draw.rectangle(inner_box, fill=0)
        # 中心点
        cb = 2 * box
        center_box = [x0 + cb, y0 + cb, x1 - cb, y1 - cb]
        shape(center_box, 255)


def _gradient_image(size: Tuple[int, int], start: Tuple[int, int, int],
                    end: Tuple[int, int, int], direction: str) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size)
    px = img.load()
    if direction == "horizontal":
        for x in range(w):
            t = x / max(1, w - 1)
            c = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
            for y in range(h):
                px[x, y] = c
    elif direction == "vertical":
        for y in range(h):
            t = y / max(1, h - 1)
            c = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
            for x in range(w):
                px[x, y] = c
    elif direction == "radial":
        cx, cy = w / 2, h / 2
        max_d = math.hypot(cx, cy)
        for y in range(h):
            for x in range(w):
                t = min(1.0, math.hypot(x - cx, y - cy) / max_d)
                px[x, y] = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
    else:  # diagonal
        for y in range(h):
            for x in range(w):
                t = (x / max(1, w - 1) + y / max(1, h - 1)) / 2
                px[x, y] = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
    return img.convert("RGBA")


def render_qr(config: QRConfig) -> Image.Image:
    """渲染完整二维码（含 logo / 背景图 / 说明文字），返回 RGBA 图像。"""
    matrix = build_matrix(config)
    box = max(1, int(config.box_size))
    n = len(matrix)
    qr_size = n * box
    origin = 0

    # 1) 前景掩码
    mask = Image.new("L", (qr_size, qr_size), 0)
    draw = ImageDraw.Draw(mask)
    _draw_module_mask(draw, matrix, config, origin, box)
    _draw_eye_mask(draw, matrix, config, origin, box)

    # 2) 前景层（纯色或渐变）
    fg = _resolve(config.fg_color)
    if config.gradient:
        fg_layer = _gradient_image((qr_size, qr_size), fg, _resolve(config.gradient_color),
                                   config.gradient_direction)
    else:
        fg_layer = Image.new("RGBA", (qr_size, qr_size), fg + (255,))

    # 3) 二维码本体：透明或纯色底
    if config.transparent_bg or config.bg_image_path:
        qr_img = Image.new("RGBA", (qr_size, qr_size), (0, 0, 0, 0))
    else:
        qr_img = Image.new("RGBA", (qr_size, qr_size), _resolve(config.bg_color) + (255,))
    qr_img.paste(fg_layer, (0, 0), mask)

    # 4) Logo
    if config.logo_path and os.path.exists(config.logo_path):
        try:
            logo = Image.open(config.logo_path).convert("RGBA")
            target = max(1, int(qr_size * config.logo_scale))
            logo.thumbnail((target, target), Image.LANCZOS)
            lw, lh = logo.size
            cx, cy = qr_size // 2, qr_size // 2
            if config.logo_bg:
                pad = int(config.logo_padding)
                bg_box = (cx - lw // 2 - pad, cy - lh // 2 - pad,
                          cx + (lw + 1) // 2 + pad, cy + (lh + 1) // 2 + pad)
                ld = ImageDraw.Draw(qr_img)
                _draw_rounded(ld, bg_box, min(lw, lh) * 0.22,
                              _resolve(config.logo_bg_color) + (255,))
            qr_img.alpha_composite(logo, (cx - lw // 2, cy - lh // 2))
        except Exception:
            pass  # logo 损坏时忽略，不影响二维码生成

    # 5) 说明文字区域
    caption_lines = [line for line in config.caption.split("\n") if line.strip()]
    font = _load_font(config.caption_font_path, int(config.caption_font_size), config.caption_bold)
    caption_h = 0
    line_heights = []
    if caption_lines:
        for line in caption_lines:
            bbox = font.getbbox(line)
            line_heights.append(bbox[3] - bbox[1])
        caption_h = sum(line_heights) + config.caption_spacing * (len(line_heights) - 1)

    total_w = qr_size
    total_h = qr_size + (caption_h + config.caption_spacing if caption_lines else 0)
    caption_top = 0 if config.caption_position == "top" else qr_size + config.caption_spacing

    # 6) 背景图
    canvas = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    if config.bg_image_path and os.path.exists(config.bg_image_path):
        try:
            bg = Image.open(config.bg_image_path).convert("RGBA")
            # cover 裁剪
            bw, bh = bg.size
            scale = max(total_w / bw, total_h / bh)
            bw2, bh2 = max(1, int(bw * scale)), max(1, int(bh * scale))
            bg = bg.resize((bw2, bh2), Image.LANCZOS)
            left, top = (bw2 - total_w) // 2, (bh2 - total_h) // 2
            bg = bg.crop((left, top, left + total_w, top + total_h))
            if config.bg_image_blur > 0:
                bg = bg.filter(ImageFilter.GaussianBlur(config.bg_image_blur))
            if config.bg_image_opacity < 1.0:
                base = Image.new("RGBA", bg.size, _resolve(config.bg_color) + (255,))
                bg = Image.blend(base, bg, max(0.0, min(1.0, config.bg_image_opacity)))
            if config.bg_image_dim > 0:
                black = Image.new("RGBA", bg.size, (0, 0, 0, int(255 * config.bg_image_dim)))
                bg = Image.alpha_composite(bg, black)
            canvas = bg
        except Exception:
            pass

    qr_y = caption_h + config.caption_spacing if config.caption_position == "top" else 0
    canvas.alpha_composite(qr_img, (0, qr_y))

    # 7) 文字
    if caption_lines:
        cd = ImageDraw.Draw(canvas)
        text_color = _resolve(config.caption_color)
        y = caption_top
        for line, lh in zip(caption_lines, line_heights):
            bbox = cd.textbbox((0, 0), line, font=font)
            tw = bbox[2] - bbox[0]
            x = (total_w - tw) // 2 - bbox[0]
            cd.text((x, y - bbox[1]), line, font=font, fill=text_color + (255,))
            y += lh + config.caption_spacing

    if config.export_scale > 1:
        canvas = canvas.resize((total_w * config.export_scale,
                                total_h * config.export_scale), Image.LANCZOS)
    return canvas


def save_qr(config: QRConfig, path: str) -> None:
    """渲染并保存到文件，自动按扩展名处理格式。"""
    img = render_qr(config)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".jpg", ".jpeg"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    img.save(path)


# ---------------------------------------------------------------------------
# 批量导出
# ---------------------------------------------------------------------------

@dataclass
class BatchItem:
    """一条批量任务：内容 + 建议文件名 + 模板名（均可为空，自动生成）。"""
    content: str
    name: str = ""
    template: str = ""


def _split_row(line: str, delimiter: str) -> List[str]:
    """按指定分隔符切一行；delimiter 支持 '\\t' 字面量、逗号、分号、竖线。"""
    if delimiter in ("\\t", "tab", "\t", "制表符"):
        parts = line.split("\t")
    elif delimiter in (",", "逗号"):
        parts = next(csv.reader([line]))
    elif delimiter in (";", "分号"):
        parts = line.split(";")
    elif delimiter in ("|", "竖线"):
        parts = line.split("|")
    else:
        parts = line.split(delimiter)
    return [p.strip() for p in parts]


def parse_text_lines(text: str, delimiter: str = "auto", name_first: bool = False) -> List[BatchItem]:
    """从多行文本解析批量任务。

    每行格式：`内容` 或 `内容<分隔符>文件名`。默认第一列是内容、第二列是文件名；
    name_first=True 时相反。空行忽略。delimiter='auto' 时逐行自动识别 Tab/逗号/分号/竖线。
    """
    items: List[BatchItem] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        row_delim = delimiter
        if delimiter in ("auto", "自动"):
            row_delim = ("\t" if "\t" in line else "," if "," in line
                         else ";" if ";" in line else "|" if "|" in line else "\t")
        parts = _split_row(line, row_delim)
        content = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        template = parts[2] if len(parts) > 2 else ""
        if name_first and name:
            content, name = name, content
        if content:
            items.append(BatchItem(content=content, name=name, template=template))
    return items


def parse_delimited_file(path: str, delimiter: str = "auto", name_first: bool = False) -> List[BatchItem]:
    """从 .txt / .csv 文件解析批量任务。

    - .txt：按行调用 parse_text_lines。
    - .csv：用 csv 模块解析（正确支持引号内逗号），第一列内容、第二列文件名。
      首行若看起来是表头（含 content/内容/url/name/名称/文件名 等）则自动跳过。
    """
    ext = os.path.splitext(path)[1].lower()
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        raw = f.read()
    if ext != ".csv":
        return parse_text_lines(raw, delimiter=delimiter, name_first=name_first)

    rows = [row for row in csv.reader(io.StringIO(raw)) if any(c.strip() for c in row)]
    items: List[BatchItem] = []
    header_words = {"content", "内容", "url", "link", "链接", "name", "名称", "文件名", "filename", "text"}
    for idx, row in enumerate(rows):
        cells = [c.strip() for c in row]
        if idx == 0 and any(c.lower().strip() in header_words for c in cells[:2]):
            continue
        content = cells[0] if cells else ""
        name = cells[1] if len(cells) > 1 else ""
        template = cells[2] if len(cells) > 2 else ""
        if name_first and name:
            content, name = name, content
        if content:
            items.append(BatchItem(content=content, name=name, template=template))
    return items


def parse_number_range(start: int, end: int, prefix: str = "", suffix: str = "",
                       pad: int = 0) -> List[BatchItem]:
    """从数字区间生成批量任务，如 start=1,end=100,prefix='NO.',pad=4。"""
    if end < start:
        start, end = end, start
    items: List[BatchItem] = []
    for i in range(start, end + 1):
        num = str(i).zfill(pad) if pad > 0 else str(i)
        value = f"{prefix}{num}{suffix}"
        items.append(BatchItem(content=value, name=value))
    return items


_INVALID_FILENAME = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_filename(name: str, fallback: str = "qrcode") -> str:
    """清洗为跨平台安全文件名（不含扩展名）。"""
    cleaned = _INVALID_FILENAME.sub("_", str(name))
    cleaned = re.sub(r"_+", "_", cleaned).strip(" _.")
    if not cleaned:
        cleaned = fallback
    return cleaned[:120]


def assign_names(items: List[BatchItem], mode: str = "custom", prefix: str = "qrcode") -> List[str]:
    """按规则给每条任务分配唯一文件名（不含扩展名）。

    mode: custom(用建议名，缺省回退序号) / index(序号) / content(用内容)。
    """
    width = max(3, len(str(len(items))))
    used: Dict[str, int] = {}
    result: List[str] = []
    for i, item in enumerate(items, 1):
        index = str(i).zfill(width)
        if mode == "index":
            stem = index
        elif mode == "content":
            stem = safe_filename(item.content, f"{prefix}_{index}")
        else:  # custom
            stem = safe_filename(item.name, "") if item.name else ""
            if not stem:
                stem = index
        base = stem
        if stem in used:
            used[stem] += 1
            stem = f"{base}_{used[base]}"
        else:
            used[stem] = 1
        result.append(stem[:120])
    return result


def _image_bytes(config: QRConfig, fmt: str) -> bytes:
    img = render_qr(config)
    if fmt.lower() in ("jpg", "jpeg"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    buf = io.BytesIO()
    img.save(buf, format="PNG" if fmt.lower() not in ("jpg", "jpeg") else "JPEG", quality=92)
    return buf.getvalue()


def export_batch_zip(base_config: QRConfig, items: List[BatchItem], out_path: str,
                     fmt: str = "png", scale: int = 1, name_mode: str = "custom",
                     name_prefix: str = "qrcode", caption_template: str = "",
                     template_resolver: Optional[Callable[[str], QRConfig]] = None,
                     progress: Optional[Callable[[int, int, str], None]] = None) -> Dict[str, object]:
    """批量渲染并打包为 ZIP。返回 {total, ok, failed:[{index,name,error}]}。

    每条任务默认继承 base_config 的全部样式，只替换 content、caption 与 export_scale。
    若 item.template 非空且提供 template_resolver，则用该模板的样式覆盖 base_config
    （文字与放大倍数仍由 caption_template / scale 决定，保证批内文字规则统一）。
    caption_template 支持占位符 {content} / {name} / {index}；为空时沿用 base_config.caption。
    """
    names = assign_names(items, mode=name_mode, prefix=name_prefix)
    ext = "jpg" if fmt.lower() in ("jpg", "jpeg") else "png"
    total = len(items)
    ok = 0
    failed: List[Dict[str, str]] = []
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for i, (item, stem) in enumerate(zip(items, names), 1):
            try:
                style_base = base_config
                if item.template and template_resolver:
                    try:
                        style_base = template_resolver(item.template)
                    except Exception:
                        pass  # 模板不存在时静默回退到当前设置
                caption = base_config.caption
                if caption_template.strip():
                    caption = (caption_template.replace("{content}", item.content)
                               .replace("{name}", stem)
                               .replace("{index}", str(i)))
                cfg = replace(style_base, content=item.content, caption=caption,
                              export_scale=max(1, int(scale)))
                zf.writestr(f"{stem}.{ext}", _image_bytes(cfg, fmt))
                ok += 1
            except Exception as e:
                failed.append({"index": str(i), "name": stem, "error": str(e)})
            if progress:
                progress(i, total, stem)
    return {"total": total, "ok": ok, "failed": failed}

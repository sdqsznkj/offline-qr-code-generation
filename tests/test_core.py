"""核心渲染逻辑测试（不依赖 GUI）。

运行： python -m unittest discover -s tests -v
"""

import os
import tempfile
import unittest
import zipfile

from qr_tool.core import (
    QRConfig, BatchItem, assign_names, build_matrix, export_batch_zip,
    parse_delimited_file, parse_number_range, parse_text_lines,
    render_qr, safe_filename, save_qr,
)


class TestCore(unittest.TestCase):
    def test_matrix_basic(self):
        cfg = QRConfig(content="hello")
        matrix = build_matrix(cfg)
        self.assertTrue(matrix)
        self.assertEqual(len(matrix), len(matrix[0]))

    def test_render_default(self):
        cfg = QRConfig(content="https://example.com")
        img = render_qr(cfg)
        self.assertGreater(img.width, 0)
        self.assertGreater(img.height, 0)
        self.assertEqual(img.mode, "RGBA")

    def test_all_module_styles(self):
        for style in ("square", "rounded", "circle", "gapped", "vertical", "horizontal"):
            with self.subTest(style=style):
                img = render_qr(QRConfig(content="style", module_style=style))
                self.assertGreater(img.width, 0)

    def test_all_eye_styles(self):
        for style in ("square", "rounded", "circle"):
            with self.subTest(style=style):
                img = render_qr(QRConfig(content="eye", eye_style=style))
                self.assertGreater(img.width, 0)

    def test_eye_aligned_inside_quiet_zone(self):
        """定位点须落在静默区内侧，静默区角落不得出现第二套自绘定位点。"""
        cfg = QRConfig(content="finder", border=4, box_size=10,
                       module_style="square", eye_style="square",
                       fg_color="#000000", bg_color="#FFFFFF")
        img = render_qr(cfg)
        n = len(build_matrix(cfg))
        # 静默区两上角应为纯背景
        self.assertEqual(img.getpixel((2, 2))[:3], (255, 255, 255))
        self.assertEqual(img.getpixel((n * 10 - 2, 2))[:3], (255, 255, 255))
        # 真正定位点外圈从 border*box 开始
        self.assertEqual(img.getpixel((4 * 10 + 2, 4 * 10 + 2))[:3], (0, 0, 0))

    def test_gradient(self):
        cfg = QRConfig(content="gradient", gradient=True, gradient_direction="radial")
        self.assertGreater(render_qr(cfg).width, 0)

    def test_caption_and_transparent(self):
        cfg = QRConfig(content="cap", caption="扫码查看\n第二行", transparent_bg=True)
        img = render_qr(cfg)
        self.assertGreater(img.height, build_matrix(cfg)[0].__len__() * cfg.box_size)

    def test_save_png_jpg(self):
        with tempfile.TemporaryDirectory() as d:
            for ext in ("png", "jpg"):
                path = os.path.join(d, f"out.{ext}")
                save_qr(QRConfig(content="save"), path)
                self.assertTrue(os.path.exists(path))
                self.assertGreater(os.path.getsize(path), 0)

    def test_config_roundtrip(self):
        cfg = QRConfig(content="round", fg_color="#123456", logo_scale=0.3)
        restored = QRConfig.from_dict(cfg.to_dict())
        self.assertEqual(restored.content, cfg.content)
        self.assertEqual(restored.fg_color, cfg.fg_color)
        self.assertEqual(restored.logo_scale, cfg.logo_scale)


class TestBatch(unittest.TestCase):
    def test_parse_text_tab_and_comma(self):
        items = parse_text_lines("https://a.com\t甲\nhttps://b.com,乙\n裸内容\n")
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].content, "https://a.com")
        self.assertEqual(items[0].name, "甲")
        self.assertEqual(items[1].name, "乙")
        self.assertEqual(items[2].name, "")

    def test_parse_text_name_first(self):
        items = parse_text_lines("甲,https://a.com", delimiter=",", name_first=True)
        self.assertEqual(items[0].content, "https://a.com")
        self.assertEqual(items[0].name, "甲")

    def test_parse_delimited_file_csv(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False,
                                         encoding="utf-8", newline="") as f:
            f.write("内容,文件名\nhttps://a.com,甲\nhttps://b.com,乙\n")
            path = f.name
        try:
            items = parse_delimited_file(path)
            self.assertEqual(len(items), 2)  # 表头跳过
            self.assertEqual(items[0].name, "甲")
        finally:
            os.unlink(path)

    def test_parse_number_range(self):
        items = parse_number_range(5, 7, prefix="NO.", pad=4)
        self.assertEqual([i.content for i in items], ["NO.0005", "NO.0006", "NO.0007"])

    def test_safe_filename_and_dedupe(self):
        self.assertEqual(safe_filename('a/b:c*?'), "a_b_c")
        names = assign_names([BatchItem("x", "同名"), BatchItem("y", "同名"), BatchItem("z")])
        self.assertEqual(names, ["同名", "同名_2", "003"])

    def test_export_batch_zip(self):
        items = [BatchItem("https://a.com", "甲"), BatchItem("https://b.com", "乙")]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "batch.zip")
            progress = []
            result = export_batch_zip(QRConfig(box_size=4), items, path,
                                      progress=lambda i, t, n: progress.append(i))
            self.assertEqual(result["total"], 2)
            self.assertEqual(result["ok"], 2)
            self.assertEqual(result["failed"], [])
            self.assertEqual(progress, [1, 2])
            with zipfile.ZipFile(path) as zf:
                self.assertSetEqual(set(zf.namelist()), {"甲.png", "乙.png"})
                self.assertGreater(zf.getinfo("甲.png").file_size, 0)

    def test_batch_item_template_and_resolver(self):
        items = parse_text_lines("A\t甲\t模板一\nB\t乙")
        self.assertEqual(items[0].template, "模板一")
        self.assertEqual(items[1].template, "")
        # 每行模板名经 resolver 覆盖样式
        from qr_tool.core import QRConfig as QC
        used = []
        def resolver(name):
            used.append(name)
            return QC(fg_color="#FF0000")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "tpl.zip")
            result = export_batch_zip(QC(box_size=4), items, path,
                                      template_resolver=resolver)
            self.assertEqual(result["ok"], 2)
            self.assertEqual(used, ["模板一"])

    def test_export_batch_jpg_caption_template(self):
        items = [BatchItem("content-A")]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "batch.zip")
            result = export_batch_zip(QRConfig(box_size=4), items, path, fmt="jpg", scale=2,
                                      name_mode="index", caption_template="{content}-{index}")
            self.assertEqual(result["ok"], 1)
            with zipfile.ZipFile(path) as zf:
                self.assertTrue(zf.namelist()[0].endswith(".jpg"))


if __name__ == "__main__":
    unittest.main()

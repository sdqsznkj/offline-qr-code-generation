"""核心渲染逻辑测试（不依赖 GUI）。

运行： python -m unittest discover -s tests -v
"""

import os
import tempfile
import unittest

from qr_tool.core import QRConfig, build_matrix, render_qr, save_qr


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


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""pngio.py 的回归测试：python3 tests/test_pngio.py，或在技能目录下 python3 -m unittest discover -s tests。

写出去再读回来要一样；ImageMagick 能出的各种 PNG（灰度加透明、调色板、1 位、16 位、隔行扫描、透明色键）都要么读对，要么明说读不了。
"""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pngio", os.path.join(HERE, "..", "scripts", "pngio.py"))
pngio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pngio)
HAS_MAGICK = shutil.which("magick") is not None


class RoundTrip(unittest.TestCase):
    def test_write_then_read(self):
        image = pngio.Image(3, 2)
        image.set_pixel(0, 0, (255, 0, 0, 255))
        image.set_pixel(2, 1, (1, 2, 3, 4))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.png")
            pngio.write(path, image)
            back = pngio.read(path)
        self.assertEqual((back.width, back.height), (3, 2))
        self.assertEqual(back.data, image.data)
        self.assertEqual(back.pixel(2, 1), (1, 2, 3, 4))
        self.assertEqual(back.transparent_pixels(), 5)

    def test_wrong_data_length(self):
        with self.assertRaises(ValueError):
            pngio.Image(2, 2, bytes(3))

    def test_not_a_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.png")
            with open(path, "wb") as fh:
                fh.write(b"hello")
            with self.assertRaises(ValueError):
                pngio.read(path)


@unittest.skipUnless(HAS_MAGICK, "需要 ImageMagick")
class ImageMagickOutputs(unittest.TestCase):
    """ImageMagick 按内容挑最省的 PNG 编码，读的那一头要把每种都认出来。"""

    def make(self, *args):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src, out = os.path.join(tmp.name, "src.png"), os.path.join(tmp.name, "out.png")
        image = pngio.Image(64, 64)
        for y in range(64):
            for x in range(64):
                colour = (17, 17, 17, 255) if 16 <= x <= 47 and 16 <= y <= 47 else (0, 0, 0, 0)
                image.set_pixel(x, y, colour)
                if 24 <= x <= 39 and 24 <= y <= 39:
                    image.set_pixel(x, y, (15, 124, 128, 255))
        pngio.write(src, image)
        subprocess.run(["magick", "-quiet", src, *args, out], check=True)
        return out

    def check_ring(self, path):
        image = pngio.read(path)
        self.assertEqual(image.pixel(18, 18), (17, 17, 17, 255))
        self.assertEqual(image.pixel(2, 2)[3], 0)
        self.assertEqual(image.pixel(2, 2)[:3], (0, 0, 0))
        return image

    def test_gray_alpha(self):
        path = self.make("-colorspace", "Gray", "-define", "png:color-type=4")
        self.assertEqual(pngio.header(path)[3], 4)
        self.assertEqual(self.check_ring(path).transparent_pixels(), 64 * 64 - 32 * 32)

    def test_gray_with_transparent_colour_key(self):
        path = self.make("-colorspace", "Gray", "-define", "png:color-type=0")
        self.assertEqual(pngio.header(path)[3], 0)
        self.assertGreater(self.check_ring(path).transparent_pixels(), 0)

    def test_palette_with_alpha(self):
        # 注意：-define png:color-type=3 写出来的是不带透明的调色板，透明要靠 -type PaletteAlpha
        path = self.make("-type", "PaletteAlpha")
        self.assertEqual(pngio.header(path)[3], 3)
        self.assertEqual(self.check_ring(path).pixel(32, 32), (15, 124, 128, 255))

    def test_one_bit_gray(self):
        path = self.make("-background", "white", "-alpha", "remove", "-alpha", "off", "-threshold", "50%", "-define", "png:bit-depth=1")
        self.assertEqual(pngio.header(path)[2:], (1, 0))
        image = pngio.read(path)
        self.assertEqual(image.transparent_pixels(), 0)
        self.assertEqual((image.pixel(2, 2), image.pixel(32, 32)), ((255, 255, 255, 255), (0, 0, 0, 255)))

    def test_truecolor_opaque(self):
        path = self.make("-alpha", "off", "-define", "png:color-type=2")
        self.assertEqual(pngio.header(path)[3], 2)
        image = pngio.read(path)
        self.assertEqual(image.transparent_pixels(), 0)
        self.assertEqual(image.pixel(18, 18), (17, 17, 17, 255))

    def test_sixteen_bit(self):
        path = self.make("-define", "png:bit-depth=16", "-define", "png:color-type=6")
        self.assertEqual(pngio.header(path)[2:], (16, 6))
        self.check_ring(path)

    def test_interlaced_is_refused(self):
        path = self.make("-interlace", "PNG")
        with self.assertRaisesRegex(ValueError, "隔行"):
            pngio.read(path)


if __name__ == "__main__":
    unittest.main()

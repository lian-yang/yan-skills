#!/usr/bin/env python3
"""appicons.py 的回归测试：python3 tests/test_appicons.py，或在技能目录下 python3 -m unittest discover -s tests。

主稿用 pngio 现画，不调生图。核对四件事：满幅主稿和主体型主稿各能出一套完整的包，包里的尺寸、透明通道和引用都对得上；
裁过圆角的主稿、不到 1024 的主稿、没给底色的主体型主稿、不空的输出目录都被挡下；--allow-small 和 --only 各自生效。
需要 ImageMagick 7（magick），没有就整组跳过。
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
spec = importlib.util.spec_from_file_location("appicons", os.path.join(SCRIPTS, "appicons.py"))
appicons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(appicons)
import measure  # noqa: E402
import pngio  # noqa: E402

HAS_MAGICK = shutil.which("magick") is not None
TEAL = (15, 124, 128, 255)
INK = (17, 17, 17, 255)
CLEAR = (0, 0, 0, 0)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def fill(image, x0, y0, x1, y1, colour):
    for y in range(y0, y1):
        for x in range(x0, x1):
            image.set_pixel(x, y, colour)


def symbol_master(path, size=1024):
    """透明底，中间一个方形的主体。"""
    image = pngio.Image(size, size)
    fill(image, size * 3 // 10, size * 3 // 10, size * 7 // 10, size * 7 // 10, INK)
    pngio.write(path, image)
    return path


def full_master(path, size=1024):
    """满幅的底色，中间一个白色的主体。"""
    image = pngio.Image(size, size)
    fill(image, 0, 0, size, size, TEAL)
    fill(image, size * 3 // 10, size * 3 // 10, size * 7 // 10, size * 7 // 10, (255, 255, 255, 255))
    pngio.write(path, image)
    return path


def rounded_master(path, size=1024):
    """四角裁了圆的满幅图标：交付时最常见的一种错。"""
    image = pngio.Image(size, size)
    r = size * 15 // 100
    fill(image, 0, 0, size, size, TEAL)
    for cx, cy in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
        for y in range(max(0, cy - r), min(size, cy + r + 1)):
            for x in range(max(0, cx - r), min(size, cx + r + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    image.set_pixel(x, y, CLEAR)
    pngio.write(path, image)
    return path


@unittest.skipUnless(HAS_MAGICK, "需要 ImageMagick")
class Pack(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.master_dir = os.path.join(self.tmp, "masters")
        self.n = 0
        os.makedirs(self.master_dir)

    def master(self, name, maker, **kw):
        path = os.path.join(self.master_dir, f"{name}-{self.n}.png")
        self.n += 1
        return maker(path, **kw)

    def out(self):
        """一个新的输出目录名；每个用例自己拿着它去跑。"""
        self.n += 1
        return os.path.join(self.tmp, f"pack-{self.n}")

    def run_cli(self, *args):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        buffer, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(buffer), redirect_stderr(errors):
            rc = appicons.main(list(args))
        return rc, buffer.getvalue() + errors.getvalue()

    def exists(self, out, *parts):
        return os.path.exists(os.path.join(out, *parts))

    def test_full_master(self):
        mono = symbol_master(os.path.join(self.master_dir, "mono.png"))
        out = self.out()
        rc, log = self.run_cli(out, "--master", self.master("full", full_master), "--monochrome", mono, "--title", "Faro")
        self.assertEqual(rc, 0, log)
        self.assertIn("56 个文件", log)
        self.assertIn("safe-zone", read(os.path.join(out, "VALIDATION.md")))
        base = os.path.join(out, "ios", "AppIcon.appiconset")
        contents = json.loads(read(os.path.join(base, "Contents.json")))
        self.assertEqual(len(contents["images"]), 18)
        self.assertEqual({(i["size"], i["scale"]) for i in contents["images"]} >= {("83.5x83.5", "2x"), ("1024x1024", "1x")}, True)
        self.assertEqual(pngio.header(os.path.join(base, "icon-83.5@2x.png"))[:2], (167, 167))
        self.assertEqual(pngio.read(os.path.join(base, "icon-1024.png")).transparent_pixels(), 0)
        res = os.path.join(out, "android", "res")
        for density, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
            self.assertEqual(pngio.header(os.path.join(res, f"mipmap-{density}", "ic_launcher.png"))[:2], (size, size))
            canvas = size * 108 // 48
            self.assertEqual(pngio.header(os.path.join(res, f"mipmap-{density}", "ic_launcher_foreground.png"))[:2], (canvas, canvas))
        root = ET.parse(os.path.join(res, "mipmap-anydpi-v26", "ic_launcher.xml")).getroot()
        self.assertEqual([c.tag for c in root], ["background", "foreground", "monochrome"])
        self.assertIn("#0F7C80", read(os.path.join(res, "values", "colors.xml")))
        store = os.path.join(out, "android", "store", "play-store-512.png")
        self.assertEqual((pngio.header(store)[:2], pngio.read(store).transparent_pixels()), ((512, 512), 0))
        self.assertEqual(pngio.header(os.path.join(out, "web", "apple-touch-icon.png"))[:2], (180, 180))
        self.assertTrue(self.exists(out, "web", "favicon.ico") and self.exists(out, "previews", "masks.png"))
        files = json.loads(read(os.path.join(out, "FILES.json")))
        self.assertEqual(len(files["files"]), 56)
        self.assertTrue(all(len(f["sha256"]) == 64 for f in files["files"] if "sha256" in f))
        self.assertEqual(sorted(os.listdir(out)), ["FILES.json", "INTEGRATION.md", "VALIDATION.md", "android", "ios", "previews", "source", "web"])

    def test_symbol_master_needs_background_then_passes(self):
        master = symbol_master(os.path.join(self.master_dir, "symbol.png"))
        refused = self.out()
        rc, log = self.run_cli(refused, "--master", master, "--only", "android")
        self.assertEqual(rc, 3)
        self.assertIn("--background", log)
        self.assertFalse(os.path.exists(refused))
        out = self.out()
        rc, log = self.run_cli(out, "--master", master, "--background", "#0F7C80", "--only", "android", "ios")
        self.assertEqual(rc, 0, log)
        self.assertNotIn("safe-zone", log)  # 通过项只写进 VALIDATION.md，不占终端
        self.assertIn("都在安全区里", read(os.path.join(out, "VALIDATION.md")))
        fg = pngio.read(os.path.join(out, "android", "res", "mipmap-xxxhdpi", "ic_launcher_foreground.png"))
        # 缩放以后边缘上可能压着一两个像素，1 % 以内算在安全区里
        self.assertLess(measure.outside_circle(measure.ink_mask(fg), 432, 432, 66 / 108), 0.001)
        icon = pngio.read(os.path.join(out, "ios", "AppIcon.appiconset", "icon-1024.png"))
        self.assertEqual(icon.transparent_pixels(), 0)
        self.assertEqual(icon.pixel(2, 2), TEAL)
        self.assertEqual(pngio.header(os.path.join(out, "ios", "AppIcon.appiconset", "icon-20@2x.png"))[:2], (40, 40))
        self.assertFalse(os.path.exists(os.path.join(out, "web")))

    def test_refuses_bad_masters(self):
        for name, maker in (("rounded", rounded_master),):
            rc, log = self.run_cli(self.out(), "--master", self.master(name, maker))
            self.assertEqual(rc, 3)
        rc, _ = self.run_cli(self.out(), "--master", self.master("small", full_master, size=512))
        self.assertEqual(rc, 3)
        wide = pngio.Image(1024, 512)
        fill(wide, 0, 0, 1024, 512, TEAL)
        path = os.path.join(self.master_dir, "wide.png")
        pngio.write(path, wide)
        self.assertEqual(self.run_cli(self.out(), "--master", path)[0], 3)

    def test_allow_small_warns(self):
        rc, log = self.run_cli(self.out(), "--master", self.master("small", full_master, size=512), "--allow-small", "--only", "web")
        self.assertEqual(rc, 0)
        self.assertIn("master-resolution", log)

    def test_refuses_non_empty_output(self):
        out = self.out()
        os.makedirs(out)
        open(os.path.join(out, "stale.txt"), "w").close()
        rc, _ = self.run_cli(out, "--master", self.master("full", full_master))
        self.assertEqual(rc, 3)

    def test_user_layers_are_used_as_is(self):
        layer = os.path.join(self.master_dir, "layer.png")
        image = pngio.Image(432, 432)
        fill(image, 100, 100, 332, 332, INK)
        pngio.write(layer, image)
        out = self.out()
        rc, log = self.run_cli(out, "--master", self.master("full", full_master), "--foreground", layer, "--only", "android")
        self.assertEqual(rc, 0, log)
        fg = pngio.read(os.path.join(out, "android", "res", "mipmap-xxxhdpi", "ic_launcher_foreground.png"))
        self.assertEqual((fg.pixel(50, 50)[3], fg.pixel(200, 200)), (0, INK))
        # 这一层探出了安全区：提醒说的是“你给的前景层”，不是“满幅画面铺在可见区里”
        self.assertIn("你给的前景层有", read(os.path.join(out, "VALIDATION.md")))
        self.assertNotIn("满幅画面铺在可见区", read(os.path.join(out, "VALIDATION.md")))

    def test_a_layer_that_stays_inside_the_safe_zone_is_fine(self):
        """吉祥物整幅当背景层、前景层给一张全透明的：角色被遮罩切角是分层的目的，不算没通过。"""
        layer = os.path.join(self.master_dir, "empty.png")
        pngio.write(layer, pngio.Image(432, 432))
        out = self.out()
        rc, log = self.run_cli(out, "--master", self.master("full", full_master), "--foreground", layer, "--background-layer",
                               self.master("full", full_master), "--only", "android")
        self.assertEqual(rc, 0, log)
        self.assertIn("前景层的墨迹都在安全区里", read(os.path.join(out, "VALIDATION.md")))

    def test_missing_magick_message(self):
        with unittest.mock.patch.object(appicons.shutil, "which", return_value=None):
            rc = appicons.main([self.out(), "--master", self.master("full", full_master)])
        self.assertEqual(rc, 3)


if __name__ == "__main__":
    unittest.main()

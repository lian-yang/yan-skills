#!/usr/bin/env python3
"""kitcheck.py 的回归测试：python3 tests/test_kitcheck.py，或在技能目录下 python3 -m unittest discover -s tests。

在临时目录里拼交付包：先用一套干净的，再把每一处能出问题的地方各弄坏一次，核对报出来的是不是那一条。
单个文件的结构检查要调 logo-design 的 svg_audit.py，没装时跳过依赖它的断言。
"""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import kitcheck  # noqa: E402
import pngio  # noqa: E402

MARK = '<path fill="{fill}" fill-rule="evenodd" d="M128 24 A104 104 0 1 1 127.9 24 Z M128 76 A52 52 0 1 0 128.1 76 Z"/>'


def svg(fill, body=None, extra=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" role="img" aria-labelledby="title">'
            f'<title id="title">Faro</title>{body or MARK.format(fill=fill)}{extra}</svg>')


def ico(*sizes):
    """一个只有文件头和目录项的 ICO：核对脚本只读这两处。"""
    data = bytearray(b"\x00\x00\x01\x00" + bytes([len(sizes), 0]))
    for size in sizes:
        data += bytes([size % 256, size % 256, 0, 0, 1, 0, 32, 0]) + (size * size * 4).to_bytes(4, "little") + (6 + 16 * len(sizes)).to_bytes(4, "little")
    return bytes(data)


def png(size, height=None):
    image = pngio.Image(size, height or size)
    image.set_pixel(0, 0, (17, 17, 17, 255))
    return image


class Kit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.write("faro-symbol-color.svg", svg("#0F7C80"))
        self.write("faro-symbol-black.svg", svg("#000000"))
        self.write("faro-symbol-white.svg", svg("#FFFFFF"))
        self.write("faro-symbol-mono-0f7c80.svg", svg("#0f7c80"))
        self.write("faro-symbol-square.svg", svg("#0F7C80", extra='<rect x="0" y="0" width="16" height="16" fill="#FFFFFF"/>'))
        self.write("LOGO.md", "# 用法\n")
        for name, size in (("faro-symbol-512.png", 512), ("apple-touch-icon.png", 180), ("icon-60@2x.png", 120)):
            pngio.write(os.path.join(self.dir, name), png(size))
        self.write("favicon.ico", ico(16, 32, 48), binary=True)

    def write(self, name, data, binary=False):
        mode = "wb" if binary else "w"
        with open(os.path.join(self.dir, name), mode) as f:
            f.write(data)
        return os.path.join(self.dir, name)

    def findings(self, *require):
        counts, found = kitcheck.run(self.dir, list(require))
        return counts, found

    def cli(self, *args):
        """跑命令行入口，吞掉它印的东西，只留退出码。"""
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            return kitcheck.main([self.dir, *args])

    def codes(self, *require):
        return {f[1] for f in self.findings(*require)[1]}

    def test_clean_kit(self):
        counts, found = self.findings("faro-symbol")
        self.assertEqual(counts, {"svg": 5, "families": 1, "rasters": 4})
        self.assertEqual([f for f in found if f[0] in (kitcheck.FAIL, kitcheck.WARN)], [])
        self.assertIn(("OK", "same-drawing", "faro-symbol：black / color / mono-0f7c80 / white 是同一张图换色。"), found)
        self.assertEqual(self.cli("--json"), 0)

    def test_redrawn_variant(self):
        self.write("faro-symbol-white.svg", svg("#FFFFFF").replace("A104 104", "A100 100"))
        self.assertIn(("FAIL", "redrawn"), {(f[0], f[1]) for f in self.findings()[1]})

    def test_second_colour_in_a_one_colour_file(self):
        self.write("faro-symbol-black.svg", svg("#000000", extra='<circle cx="20" cy="20" r="6" fill="#FF0000"/>'))
        found = self.findings()[1]
        self.assertIn(("FAIL", "not-one-colour"), {(f[0], f[1]) for f in found})
        self.assertIn(("FAIL", "redrawn"), {(f[0], f[1]) for f in found})  # 多画了一个圆，图形也变了

    def test_missing_variants(self):
        os.remove(os.path.join(self.dir, "faro-symbol-white.svg"))
        codes = self.codes("faro-symbol", "faro-lockup")
        self.assertTrue({"missing-variant", "missing-family"} <= codes)

    def test_short_hex_and_currentcolour(self):
        self.write("faro-symbol-black.svg", svg("#000").replace("#000000", "#000"))
        self.write("faro-symbol-white.svg", svg("currentColor"))
        self.assertNotIn("not-one-colour", self.codes())

    def test_upstream_rules_come_through_unchanged(self):
        """活文字和 <image> 是上游的规则：这里不再各报一遍，原样带过来，级别和规则名都跟上游一样。"""
        self.write("faro-lockup-color.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 256">'
                                             '<text x="10" y="100" font-family="Helvetica" font-size="80">Faro</text>'
                                             '<image href="logo.png" x="0" y="0" width="64" height="64"/></svg>')
        found = self.findings("faro-lockup")[1]
        if not os.path.exists(os.path.expanduser(kitcheck.AUDIT)):
            self.assertIn(("INFO", "no-upstream"), {(f[0], f[1]) for f in found})
            return
        self.assertIn(("FAIL", "upstream:live-text"), {(f[0], f[1]) for f in found})
        self.assertIn(("FAIL", "upstream:raster-image"), {(f[0], f[1]) for f in found})
        self.assertNotIn("external-ref", {f[1] for f in found})
        self.assertNotIn("font-dependency", {f[1] for f in found})

    def test_rules_upstream_does_not_have(self):
        self.write("faro-lockup-color.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 256" '
                                             'xmlns:xlink="http://www.w3.org/1999/xlink">'
                                             '<use xlink:href="parts.svg#a" x="0" y="0"/>'
                                             '<defs><font id="f"><font-face font-family="x"/></font></defs></svg>')
        found = self.findings("faro-lockup")[1]
        self.assertIn(("FAIL", "external-ref"), {(f[0], f[1]) for f in found})
        self.assertIn(("FAIL", "font-dependency"), {(f[0], f[1]) for f in found})
        self.assertIn(("FAIL", "missing-variant"), {(f[0], f[1]) for f in found})

    def test_broken_xml_and_no_viewbox(self):
        self.write("faro-avatar-color.svg", "<svg><path></svg>")
        self.write("faro-badge-color.svg", '<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>')
        found = self.findings()[1]
        self.assertIn("svg-parse", {f[1] for f in found})
        if os.path.exists(os.path.expanduser(kitcheck.AUDIT)):
            # 没有 viewBox 是上游的规则，级别也跟上游：WARN
            self.assertIn(("WARN", "upstream:no-viewbox"), {(f[0], f[1]) for f in found})
            self.assertNotIn("no-viewbox", {f[1] for f in found})

    def test_clippath_is_a_warning_but_mask_is_upstream(self):
        self.write("faro-avatar-color.svg", svg("#111", extra='<clipPath id="c"><rect width="9" height="9"/></clipPath>'))
        self.write("faro-badge-color.svg", svg("#111", extra='<mask id="m"><rect width="9" height="9"/></mask>'))
        found = self.findings()[1]
        self.assertEqual([f[2].split(" ")[0] for f in found if f[1] == "unbaked"], ["faro-avatar-color.svg"])
        self.assertEqual({f[0] for f in found if f[1] == "unbaked"}, {kitcheck.WARN})
        self.assertNotIn("style-block", {f[1] for f in found})

    def test_png_sizes_and_ico(self):
        self.assertEqual({f[0] for f in self.findings()[1]} <= {kitcheck.OK}, True)
        pngio.write(os.path.join(self.dir, "faro-symbol-256.png"), png(200))
        shutil.copyfile(os.path.join(self.dir, "faro-symbol-512.png"), os.path.join(self.dir, "icon-512.png"))
        self.write("favicon.ico", ico(16, 32), binary=True)
        found = self.findings()[1]
        self.assertEqual([f[2] for f in found if f[1] == "png-size" and f[0] == kitcheck.FAIL], ["faro-symbol-256.png 是 200×200，文件名说的是长边 256。"])
        # 横版的 -1200 是长边：1200×501 合法
        pngio.write(os.path.join(self.dir, "faro-horizontal-1200.png"), png(1200, 501))
        self.assertEqual([f[2] for f in self.findings()[1] if f[1] == "png-size" and f[0] == kitcheck.FAIL],
                         ["faro-symbol-256.png 是 200×200，文件名说的是长边 256。"])
        self.assertIn(("FAIL", "ico"), {(f[0], f[1]) for f in found})

    def test_missing_guide(self):
        os.remove(os.path.join(self.dir, "LOGO.md"))
        self.assertIn(("WARN", "no-guide"), {(f[0], f[1]) for f in self.findings()[1]})
        self.assertEqual(self.cli(), 0)

    def test_expected_pixels(self):
        self.assertEqual(kitcheck.expected_pixels("apple-touch-icon.png"), 180)
        self.assertEqual(kitcheck.expected_pixels("icon-83.5@2x.png"), 167)
        self.assertEqual(kitcheck.expected_pixels("faro-symbol-512.png"), 512)
        self.assertIsNone(kitcheck.expected_pixels("board.png"))

    def test_hexcolor(self):
        self.assertEqual(kitcheck.hexcolor("#0Fc"), "#00ffcc")
        self.assertEqual(kitcheck.hexcolor("WHITE"), "#ffffff")
        self.assertEqual(kitcheck.hexcolor("none"), "none")
        self.assertEqual(kitcheck.hexcolor("currentColor"), "currentcolor")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""measure.py 的回归测试：python3 tests/test_measure.py，或在技能目录下 python3 -m unittest discover -s tests。

连块、数洞、和参照图比这几步先用画出来的像素阵测，不依赖浏览器。然后用真的渲染跑四个小图：小圆点缩没的、窄缝粘死的、
顶着画布边的、带底板的。渲染要用 Chrome 和 logo-design 技能的 render_png.py，缺哪个就跳过那一组。
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import measure  # noqa: E402
import pngio  # noqa: E402

RENDERER = os.path.expanduser(measure.DEFAULT_RENDERER)
CAN_RENDER = os.path.exists(RENDERER) and shutil.which(sys.executable) is not None and measure.view_box is not None


def rectangle(image, x0, y0, x1, y1, colour=(0, 0, 0, 255)):
    for y in range(y0, y1):
        for x in range(x0, x1):
            image.set_pixel(x, y, colour)


class Topology(unittest.TestCase):
    def mask(self, *boxes, width=32, height=32):
        image = pngio.Image(width, height)
        for box in boxes:
            rectangle(image, *box)
        return measure.ink_mask(image)

    def test_counts_parts_and_holes(self):
        # 一个方框（中间一个洞）加一个独立的小方块
        frame = [(4, 4, 20, 20), (8, 8, 16, 16)]
        image = pngio.Image(32, 32)
        rectangle(image, *frame[0])
        rectangle(image, *frame[1], (0, 0, 0, 0))
        rectangle(image, 26, 4, 30, 8)
        r = measure.measure_mask(measure.ink_mask(image), 32, 32)
        self.assertEqual((r["parts"], r["holes"]), (2, 1))
        self.assertEqual(r["smallest_part"], 4)
        self.assertEqual(r["smallest_hole"], 8)
        self.assertEqual(r["bbox"], [4, 4, 30, 20])
        self.assertEqual(r["margins"], {"left": 4, "right": 2, "top": 4, "bottom": 12})

    def test_empty_mask(self):
        r = measure.measure_mask(bytearray(16), 4, 4)
        self.assertIsNone(r["bbox"])
        self.assertEqual(r["parts"], 0)

    def test_gap_to_border_is_not_a_hole(self):
        m = self.mask((0, 0, 16, 16), (20, 0, 32, 16))
        r = measure.measure_mask(m, 32, 32)
        self.assertEqual((r["parts"], r["holes"]), (2, 0))

    def test_lost_part(self):
        ref = measure.measure_mask(self.mask((2, 2, 30, 30), (40, 2, 44, 6), width=64, height=64), 64, 64)
        small = measure.measure_mask(self.mask((1, 1, 15, 15), width=16, height=16), 16, 16)
        lost = measure.compare(ref, small, 16, 16)
        self.assertEqual([f[:2] for f in lost], [(measure.FAIL, "parts-lost")])
        self.assertIn("4×4", lost[0][2])
        self.assertEqual([f[0] for f in measure.compare(ref, small, 16, 32)], [measure.INFO])

    def test_split_part(self):
        ref = measure.measure_mask(self.mask((2, 2, 30, 30)), 32, 32)
        split = measure.measure_mask(self.mask((2, 2, 30, 15), (2, 17, 30, 30)), 32, 32)
        self.assertEqual([f[1] for f in measure.compare(ref, split, 32, 32)], ["parts-split"])

    def test_holes(self):
        frame = pngio.Image(32, 32)
        rectangle(frame, 2, 2, 30, 30)
        rectangle(frame, 12, 12, 20, 20, (0, 0, 0, 0))
        ref = measure.measure_mask(measure.ink_mask(frame), 32, 32)
        self.assertEqual(ref["holes"], 1)
        rectangle(frame, 12, 12, 20, 20)
        solid = measure.measure_mask(measure.ink_mask(frame), 32, 32)
        self.assertEqual([f[1] for f in measure.compare(ref, solid, 32, 32)], ["holes-lost"])
        rectangle(frame, 12, 12, 20, 20, (0, 0, 0, 0))
        rectangle(frame, 15, 12, 17, 20)
        divided = measure.measure_mask(measure.ink_mask(frame), 32, 32)
        self.assertEqual([f[:2] for f in measure.compare(ref, divided, 32, 32)], [(measure.WARN, "holes-new")])

    def test_thin_and_small_hole(self):
        ref = measure.measure_mask(self.mask((2, 2, 30, 30)), 32, 32)
        thin = measure.measure_mask(self.mask((2, 2, 30, 3)), 32, 32)
        self.assertEqual([f[1] for f in measure.compare(ref, thin, 32, 32)], ["thin"])
        self.assertEqual(measure.compare(ref, thin, 16, 32), [])
        frame = pngio.Image(32, 32)
        rectangle(frame, 2, 2, 30, 30)
        rectangle(frame, 14, 14, 16, 16, (0, 0, 0, 0))
        narrow = measure.measure_mask(measure.ink_mask(frame), 32, 32)
        self.assertEqual(narrow["smallest_hole"], 2)
        rectangle(frame, 14, 14, 15, 16)
        self.assertEqual(measure.measure_mask(measure.ink_mask(frame), 32, 32)["smallest_hole"], 1)

    def test_outside_circle(self):
        m = self.mask((8, 8, 24, 24))
        self.assertEqual(measure.outside_circle(m, 32, 32, 1.0), 0.0)
        corner = self.mask((0, 0, 32, 32))
        self.assertAlmostEqual(measure.outside_circle(corner, 32, 32, 1.0), 1 - 0.7854, places=1)
        self.assertEqual(measure.outside_circle(bytearray(32 * 32), 32, 32, 0.5), 0.0)

    def test_tile_mask_needs_uniform_opaque_corners(self):
        image = pngio.Image(8, 8)
        rectangle(image, 0, 0, 8, 8, (15, 124, 128, 255))
        rectangle(image, 3, 3, 5, 5, (255, 255, 255, 255))
        mask, bg = measure.tile_mask(image)
        self.assertEqual(bg, (15, 124, 128, 255))
        self.assertEqual(sum(mask), 4)
        rectangle(image, 0, 0, 8, 8, (15, 124, 128, 0))
        self.assertEqual(measure.tile_mask(image), (bytearray(64), None))

    def test_tile_mask_tolerates_noisy_corners(self):
        """生成的图标底色常带一点噪点：四角相差不超过 8 级照量，底色取平均；差得更多就不按底板量。"""
        image = pngio.Image(8, 8)
        rectangle(image, 0, 0, 8, 8, (15, 124, 128, 255))
        rectangle(image, 3, 3, 5, 5, (255, 255, 255, 255))
        for x, y, colour in ((0, 0, (19, 117, 122, 255)), (7, 0, (16, 117, 121, 255)), (0, 7, (19, 114, 122, 255)), (7, 7, (18, 117, 122, 255))):
            image.set_pixel(x, y, colour)
        mask, bg = measure.tile_mask(image)
        self.assertEqual(bg, (18, 116, 122, 255))   # 四角的平均
        self.assertEqual(sum(mask), 4)
        image.set_pixel(7, 7, (60, 160, 160, 255))
        self.assertEqual(measure.tile_mask(image), (bytearray(64), None))

    def tile(self, colour=(15, 124, 128, 255)):
        image = pngio.Image(256, 256)
        rectangle(image, 0, 0, 256, 256, colour)
        return image

    def report(self, ref):
        result = {"file": "x.png", "min": 32, "canvas": [256, 256], "reference": ref, "sizes": [], "findings": []}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            measure.print_report(result)
        return out.getvalue()

    def test_specks_and_pinholes_are_counted_not_kept(self):
        """生成的图底色带噪点、主体里有细小杂点：不到画布万分之一的碎屑和针孔不算零件和洞，只在行尾报数。"""
        image = self.tile()
        rectangle(image, 72, 72, 184, 184, (255, 255, 255, 255))
        rectangle(image, 110, 110, 130, 130, (15, 124, 128, 255))   # 真的洞
        rectangle(image, 10, 10, 12, 12, (255, 255, 255, 255))      # 碎屑，4 像素
        rectangle(image, 150, 80, 152, 82, (15, 124, 128, 255))     # 针孔，4 像素
        self.assertEqual(measure.speck_area(256, 256), 7)
        mask, _ = measure.tile_mask(image)
        ref = measure.measure_mask(mask, 256, 256, measure.speck_area(256, 256))
        self.assertEqual((ref["parts"], ref["holes"], ref["specks"], ref["pinholes"]), (1, 1, 1, 1))
        self.assertIn("留白 左72 右72 上72 下72   没算 1 处碎屑、1 个针孔\n", self.report(ref))

    def test_pinholes_alone_read_well(self):
        """只有针孔没有碎屑时，行尾照样有“没算”，不能只剩一个顿号开头的数。"""
        image = self.tile()
        rectangle(image, 72, 72, 184, 184, (255, 255, 255, 255))
        rectangle(image, 150, 80, 152, 82, (15, 124, 128, 255))
        mask, _ = measure.tile_mask(image)
        ref = measure.measure_mask(mask, 256, 256, 7)
        self.assertEqual((ref["specks"], ref["pinholes"]), (0, 1))
        tail = next(line for line in self.report(ref).splitlines() if "留白" in line).split("留白")[1]
        self.assertTrue(tail.endswith("没算 1 个针孔"), tail)
        self.assertNotIn("、", tail)

    def test_uneven_and_textured_tiles(self):
        """四角不匀报 INFO 的 tile-uneven，不报成空图；底色上碎块太多报 tile-textured。"""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tile.png")
            image = self.tile()
            rectangle(image, 72, 72, 184, 184, (255, 255, 255, 255))
            rectangle(image, 200, 0, 256, 56, (60, 160, 160, 255))   # 光顶到了右上角
            pngio.write(path, image)
            result = measure.measure_file(path, [], 128, 32, "unused", tmp, tile=True)
            self.assertEqual([(f[0], f[1]) for f in result["findings"]], [("INFO", "tile-uneven")])

            image = self.tile()
            rectangle(image, 72, 72, 184, 184, (255, 255, 255, 255))
            for i in range(40):                                       # 底色上 40 块 6×6 的杂色
                rectangle(image, 4 + (i % 8) * 30, 4 + (i // 8) * 60, 10 + (i % 8) * 30, 10 + (i // 8) * 60, (60, 160, 160, 255))
            pngio.write(path, image)
            result = measure.measure_file(path, [], 128, 32, "unused", tmp, tile=True)
            self.assertIn(("INFO", "tile-textured"), [(f[0], f[1]) for f in result["findings"]])


@unittest.skipUnless(CAN_RENDER, "需要 Chrome 和 logo-design 的 render_png.py")
class Rendered(unittest.TestCase):
    SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">%s</svg>'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = os.path.join(self.tmp.name, "renders")
        os.makedirs(self.work)

    def svg(self, name, body):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.SVG % body)
        return path

    def run_cli(self, *args):
        proc = subprocess.run([sys.executable, os.path.join(SCRIPTS, "measure.py"), *args, "--json"], capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout)

    def test_vanishing_dot_fails_at_32(self):
        path = self.svg("dot.svg", '<g fill="#111"><circle cx="96" cy="144" r="72"/><circle cx="208" cy="56" r="5"/></g>')
        rc, results = self.run_cli(path, "--keep", self.work)
        codes = {(f[1], msg.split("：")[0]) for f in results[0]["findings"] for msg in [f[2]]}
        self.assertEqual(rc, 1)
        self.assertIn(("parts-lost", "32 px"), codes)
        self.assertIn(("parts-lost", "16 px"), {c for c in codes})
        self.assertEqual([f[0] for f in results[0]["findings"] if f[2].startswith("16 px")], ["INFO"])
        self.assertEqual(sorted(os.listdir(self.work)), ["dot.svg-128.png", "dot.svg-16.png", "dot.svg-32.png", "dot.svg-48.png"])

    def test_narrow_gap_closes(self):
        path = self.svg("gap.svg", '<g fill="#111"><rect x="40" y="32" width="84" height="192" rx="16"/><rect x="132" y="32" width="84" height="192" rx="16"/></g>')
        rc, results = self.run_cli(path)
        self.assertEqual(rc, 1)
        self.assertEqual([(f[1], f[2].split("：")[0]) for f in results[0]["findings"]], [("parts-lost", "16 px"), ("parts-lost", "32 px")])
        self.assertEqual([f[0] for f in results[0]["findings"]], ["INFO", "FAIL"])

    def test_clean_ring_passes_and_min_16(self):
        path = self.svg("ring.svg", '<path fill="#111" fill-rule="evenodd" d="M128 24 A104 104 0 1 1 127.9 24 Z M128 76 A52 52 0 1 0 128.1 76 Z"/>')
        rc, results = self.run_cli(path)
        self.assertEqual((rc, results[0]["findings"]), (0, []))
        self.assertEqual([r["size"] for r in results[0]["sizes"]], [16, 32, 48])

    def test_touches_edge_and_sits_low(self):
        edge = self.svg("edge.svg", '<circle cx="128" cy="128" r="128" fill="#111"/>')
        low = self.svg("low.svg", '<circle cx="128" cy="172" r="60" fill="#111"/>')
        rc, results = self.run_cli(edge, low)
        self.assertEqual(rc, 1)
        self.assertEqual([f[1] for f in results[0]["findings"]], ["touches-edge"])
        self.assertEqual([f[1] for f in results[1]["findings"]], ["sits-low"])

    def test_wide_svg_keeps_short_side(self):
        path = self.svg("wide.svg", "")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 256"><rect x="16" y="96" width="480" height="64" fill="#111"/></svg>')
        rc, results = self.run_cli(path)
        self.assertEqual(rc, 0, results[0]["findings"])
        self.assertEqual([(r["width"], r["height"]) for r in results[0]["sizes"]], [(32, 16), (64, 32), (96, 48)])

    def test_png_tile_and_safe(self):
        image = pngio.Image(256, 256)
        rectangle(image, 0, 0, 256, 256, (15, 124, 128, 255))
        rectangle(image, 72, 72, 184, 184, (255, 255, 255, 255))
        tile = os.path.join(self.tmp.name, "tile.png")
        pngio.write(tile, image)
        rc, results = self.run_cli(tile, "--tile")
        self.assertEqual((rc, [f[1] for f in results[0]["findings"]]), (0, ["symbol-size"]))
        self.assertIn("44%", results[0]["findings"][0][2])
        rc, results = self.run_cli(tile, "--tile", "--safe", "0.3")
        self.assertEqual((rc, {f[1] for f in results[0]["findings"]}), (1, {"outside-safe", "symbol-size"}))

        ring = pngio.Image(108, 108)
        rectangle(ring, 21, 21, 87, 87)
        layer = os.path.join(self.tmp.name, "layer.png")
        pngio.write(layer, ring)
        rc, results = self.run_cli(layer, "--safe", "0.611")
        self.assertEqual((rc, [f[1] for f in results[0]["findings"]]), (1, ["outside-safe"]))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""wordmark.swift 的回归测试：python3 tests/test_wordmark.py，或在技能目录下 python3 -m unittest discover -s tests。

用系统自带的字体真跑一遍：转出来的 SVG 里没有 <text>，只有路径；字体自带的字距表默认生效；缺字和写错的字体名以退出码 2 报出来。
需要 swift 工具链，没有就整组跳过。
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "wordmark.swift")
HAS_SWIFT = shutil.which("swift") is not None


@unittest.skipUnless(HAS_SWIFT, "需要 swift 工具链")
class Wordmark(unittest.TestCase):
    def run_swift(self, *args):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = os.path.join(tmp.name, "w.svg")
        if "--out" in args:
            args = [a if a != "--out" else "--out" for a in args]
            args[args.index("--out") + 1] = out
        proc = subprocess.run(["swift", SCRIPT, *args], capture_output=True, text=True)
        body = ""
        if os.path.exists(out):
            with open(out, encoding="utf-8") as fh:
                body = fh.read()
        return proc.returncode, proc.stdout, proc.stderr, body

    def test_outlines_and_metrics(self):
        rc, stdout, stderr, body = self.run_swift("--font", "Helvetica", "--text", "Harbor", "--cap", "112", "--out", "x.svg")
        self.assertEqual((rc, stderr), (0, ""))
        report = json.loads(stdout)
        self.assertEqual(report["font"], "Helvetica")
        self.assertEqual(report["glyphs"], 6)
        self.assertAlmostEqual(report["capHeight"], 112)
        self.assertLess(report["capLineY"], report["xLineY"])
        self.assertNotIn("<text", body)
        self.assertEqual(body.count("<path"), 6)
        self.assertIn('id="wordmark"', body)
        self.assertTrue(body.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '))

    def test_merge_and_upper(self):
        rc, _, _, body = self.run_swift("--font", "AvenirNext-DemiBold", "--text", "harbor", "--upper", "--merge", "--out", "x.svg")
        self.assertEqual((rc, body.count("<path")), (0, 1))
        self.assertIn("<title id=\"title\">HARBOR</title>", body)

    def test_font_kerning_is_on_by_default(self):
        def width(*extra):
            return json.loads(self.run_swift("--font", "Helvetica", "--text", "AV", *extra, "--out", "x.svg")[1])["width"]
        self.assertLess(width(), width("--no-kern"))
        self.assertGreater(width("--tracking", "50"), width())

    def test_file_font_and_missing_glyph(self):
        rc, stdout, stderr, body = self.run_swift("--font", "PingFangSC-Semibold", "--text", "海港记账", "--merge", "--out", "x.svg")
        self.assertEqual((rc, json.loads(stdout)["glyphs"]), (0, 4))
        rc, _, stderr, body = self.run_swift("--font", "AvenirNext-Regular", "--text", "海港", "--out", "x.svg")
        self.assertEqual(rc, 2)
        self.assertIn("补的", stderr)
        self.assertIn("<path", body)

    def test_unknown_font(self):
        rc, _, stderr, _ = self.run_swift("--font", "NoSuchFontAtAll", "--text", "Ab", "--out", "x.svg")
        self.assertEqual(rc, 2)
        self.assertIn("没找到字体", stderr)

    def test_bad_arguments(self):
        self.assertEqual(self.run_swift("--text", "Ab", "--out", "x.svg")[0], 1)
        self.assertEqual(self.run_swift("--font", "Helvetica", "--size", "abc", "--text", "Ab", "--out", "x.svg")[0], 1)

    def test_list(self):
        proc = subprocess.run(["swift", SCRIPT, "--list", "helvetica"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Helvetica Neue\tHelveticaNeue", proc.stdout)
        self.assertIn("Avenir", "\n".join(subprocess.run(["swift", SCRIPT, "--list", "avenir"], capture_output=True, text=True).stdout.splitlines()[:1]))


if __name__ == "__main__":
    unittest.main()

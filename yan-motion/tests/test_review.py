#!/usr/bin/env python3
"""review.py 的回归测试：python3 tests/test_review.py，或在技能目录下 python3 -m unittest discover -s tests。

被测的文件都是用 ffmpeg 现合成的三秒小片子，不依赖任何真实的成片：白底上一个黑块在一秒时出现，
一个正弦波在同一刻开始响。另有两个反例，用来确认工具在该报的时候会报：
声音晚一百毫秒的版本，和第一帧是纯色、没有声音的版本。本机没有 ffmpeg 时整个跳过。
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "review.py")

import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

FPS, CUT_AT = 30, 1.0
# The black block sits at x 40–159, y 40–99 of the 320x180 frame; the red one at x 200–239, y 100–139.
BOX = "drawbox=x=40:y=40:w=120:h=60:color=black:t=fill:enable='gte(t,1)',drawbox=x=200:y=100:w=40:h=40:color=red:t=fill"


def make_film(path, sound_at=1.0, picture=BOX, silent=False):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=3"]
    if silent:
        cmd += ["-vf", picture]
    else:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3",
                "-vf", picture, "-af", f"volume=volume='if(lt(t,{sound_at}),0,1)':eval=frame",
                "-c:a", "aac"]
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", path], check=True)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg and ffprobe")
class ReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="yan-motion-test-")
        cls.ok = os.path.join(cls.dir, "ok.mp4")
        cls.late = os.path.join(cls.dir, "late.mp4")
        cls.blank = os.path.join(cls.dir, "blank.mp4")
        make_film(cls.ok)
        make_film(cls.late, sound_at=1.1)
        make_film(cls.blank, picture="null", silent=True)
        cls.inf = review.info(cls.ok)
        cls.diffs = review.picture_diffs(cls.ok, cls.inf)
        cls.env = review.envelope(cls.ok)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_probe_reads_the_file_and_flags_nothing(self):
        inf = review.probe(self.ok)
        self.assertEqual((inf["width"], inf["height"]), (320, 180))
        self.assertAlmostEqual(inf["fps"], 30)
        self.assertEqual(inf["frames"], 90)
        self.assertEqual(inf["flags"], [])

    def test_probe_flags_a_flat_first_frame_and_a_silent_file(self):
        flags = review.probe(self.blank)["flags"]
        self.assertTrue(any("frame 0 is one flat colour" in flag for flag in flags), flags)
        self.assertTrue(any("no audio stream" in flag for flag in flags), flags)

    def test_the_cut_is_found_on_its_frame(self):
        p = review.picture_at(self.diffs, CUT_AT, FPS, 0.3)
        self.assertEqual((p["state"], p["frame"]), ("cut", 30))
        self.assertEqual(p["span"], (30, 30))

    def test_a_still_stretch_is_still(self):
        for t in (0.2, 0.5, 2.5):
            self.assertEqual(review.picture_at(self.diffs, t, FPS, 0.3)["state"], "still")

    def test_a_sliding_block_is_a_move_not_a_cut(self):
        # A block that appears and slides for twelve frames: its largest step is its first, so it is a move.
        move = os.path.join(self.dir, "move.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y",
                        "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=3",
                        "-f", "lavfi", "-i", "color=c=black:s=60x60:r=30:d=3",
                        "-filter_complex",
                        "[0:v][1:v]overlay=x='40+100*min(1,max(0,(t-1)/0.4))':y=40:enable='gte(t,1)'",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", move], check=True)
        diffs = review.picture_diffs(move, review.info(move))
        p = review.picture_at(diffs, 1.05, FPS, 0.3)
        self.assertEqual(p["state"], "move")
        first, stop = p["span"]
        self.assertTrue(12 <= stop - first + 1 <= 15, p)  # from the frame it appears to the frame it stops

    def test_hard_cuts_lists_the_cut(self):
        self.assertEqual([n for n, _ in review.hard_cuts(self.diffs)], [30])

    def test_sound_and_picture_land_together(self):
        s = review.sound_at(CUT_AT, self.env, 0.3)
        self.assertIsNotNone(s["onset"])
        self.assertGreaterEqual(s["after_db"] - s["before_db"], review.CLEAR)
        self.assertLessEqual(abs(s["offset_ms"]), 1000 / FPS)

    def test_a_sound_that_comes_late_is_reported_late(self):
        s = review.sound_at(CUT_AT, review.envelope(self.late), 0.3)
        self.assertIsNone(s["onset"])  # nothing lands on the cut itself
        self.assertIsNotNone(s["later"])
        self.assertGreaterEqual(s["later"] - CUT_AT, 0.09)

    def test_where_the_sound_never_jumps_nothing_is_reported(self):
        for t in (0.5, 2.5):
            s = review.sound_at(t, self.env, 0.3)
            self.assertIsNone(s["onset"])
            self.assertIsNone(s["later"])

    def test_sheet_labels_every_tile_with_its_time(self):
        out = os.path.join(self.dir, "sheet.png")
        pages = review.sheet(self.ok, out, fps=2, cols=3, rows=2, cell=160)
        self.assertEqual([p["times"] for p in pages], [[0, 0.5, 1, 1.5, 2, 2.5]])
        size = review.info(out)
        band = 5 * review.tile_pixels(160) + 8
        self.assertEqual((size["width"], size["height"]), (3 * 160, 2 * (90 + band)))

    def test_a_long_film_is_split_into_numbered_sheets(self):
        pages = review.sheet(self.ok, os.path.join(self.dir, "pages.png"), fps=10, cols=4, rows=2, cell=80)
        self.assertEqual([os.path.basename(p["file"]) for p in pages],
                         ["pages-01.png", "pages-02.png", "pages-03.png", "pages-04.png"])
        self.assertEqual(pages[0]["times"], [round(0.1 * i, 3) for i in range(8)])
        self.assertEqual(pages[0]["rows"], 2)
        self.assertLessEqual(len(pages[3]["times"]), 8)  # the last sheet is short

    def test_strips_center_on_the_first_frame_after_the_cut(self):
        out = os.path.join(self.dir, "strip.png")
        images = review.strips(self.ok, out, [CUT_AT], fps=10, around=0.3, cols=3, per_image=1, cell=160)
        cut = images[0]["cuts"][0]
        self.assertEqual(cut["frame"], 30)
        self.assertEqual(cut["frames"], [21, 24, 27, 30, 33, 36])
        self.assertEqual(cut["mark"], 3)  # the fourth tile is frame 30
        self.assertTrue(os.path.exists(out))

    def test_strips_refuse_a_rate_that_misses_frames(self):
        with self.assertRaises(SystemExit):
            review.strips(self.ok, os.path.join(self.dir, "x.png"), [CUT_AT], fps=7, cell=80)

    def test_bbox_and_colorbbox_measure_a_still(self):
        still = os.path.join(self.dir, "still.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", self.ok, "-frames:v", "1", still], check=True)
        b = review.bbox(still, 128, 0, 0, 160, 90, scale=2)
        self.assertEqual((b["x0"], b["y0"]), (40, 40))
        self.assertIsNone(review.bbox(still, 128, 0, 0, 30, 30))
        c = review.colorbbox(still, (255, 0, 0), 24)
        self.assertAlmostEqual(c["x0"], 200, delta=1)
        self.assertAlmostEqual(c["y0"], 100, delta=1)
        self.assertAlmostEqual(c["x1"] - c["x0"] + 1, 40, delta=2)
        self.assertIsNone(review.colorbbox(still, (0, 255, 0), 24))

    def test_loudness_follows_the_sections(self):
        r = review.loudness(self.ok, ["quiet:0-1", "tone:1-3"])
        quiet, tone = (row["rms"] for row in r["rows"])
        self.assertLess(quiet, -60)
        self.assertGreater(tone - quiet, 40)
        lufs, peak = r["integrated"]
        self.assertLess(lufs, 0)
        self.assertLessEqual(peak, 0)

    def test_loudness_without_sections_reads_one_per_second(self):
        rows = review.loudness(self.ok, [])["rows"]
        self.assertEqual([row["label"] for row in rows], ["0", "1", "2"])

    def test_a_missing_file_is_named(self):
        with self.assertRaises(SystemExit) as caught:
            review.probe(os.path.join(self.dir, "nope.mp4"))
        self.assertIn("no such file", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

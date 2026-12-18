#!/usr/bin/env python3
"""scorecheck.py 的回归测试：python3 tests/test_scorecheck.py，或在技能目录下 python3 -m unittest discover -s tests。

每个用例在临时目录里写一小页总谱，核对检查结果里该有的那一行。时长规则单独测一遍：三连音、
和弦、多小节休止、附点、换拍子都要和 om 数出来的一样。最后拿本技能自己的配乐模板当样本：
它必须是干净的，改坏一个小节后必须被报出来。装了 node 和 huashu-motion 时，再让 om 自己的
解析器读一遍同样的页面（--engine）。
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("scorecheck", os.path.join(HERE, "..", "scripts", "scorecheck.py"))
scorecheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorecheck)

PAGE = """<html><body>
<script type="text/vnd.abc" id="om-score">
X:1
T:test
M:4/4
L:1/8
Q:1/4=120
K:Am
%s
</script>
<script>
  OM.music({ bpm: %s });
  const B = (n) => OM.beat(n);
  const tl = gsap.timeline({ paused: true });
  tl.addLabel('scene:hook', B(0)).addLabel('scene:end', B(4))%s;
  tl.to({}, { duration: %s });
  window.__timelines['film'] = tl;
</script>
</body></html>
"""
CLEAN = "V:PLK inst=synpluck\n!mark:hook! E2 A B c2 z2 | !mark:end! B2 z6 |\nV:DK inst=drums kit=808\nC,,2 C,,2 C,,2 C,,2 | [^C,D,,]2 z6 |"
PINNED = "nothing pins the score to the picture: no !mark! in it matches a scene label, so om starts the whole score 50 ms after the first frame"


class PageCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="yan-motion-score-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def page(self, music=CLEAN, bpm=120, extra_labels="", duration=4, name="index.html"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(PAGE % (music, bpm, extra_labels, duration))
        return path


class ScorecheckTest(PageCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="yan-motion-score-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def page(self, music=CLEAN, bpm=120, extra_labels="", duration=4, name="index.html"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(PAGE % (music, bpm, extra_labels, duration))
        return path

    def test_a_score_that_adds_up_is_clean(self):
        report = scorecheck.check(self.page())
        self.assertEqual(report["problems"], [])
        self.assertEqual((report["bars"], report["seconds"]), (2, 4.0))
        self.assertAlmostEqual(report["bpm"], 120)

    def test_a_bar_one_eighth_too_long_is_found(self):
        path = self.page(music="V:DK inst=drums kit=808\n^F,,^F,, [D,,^F,,]^F,, A,,/A,, A,,/A,, D,,/D,,/D,,/D,,/ |\nz8 |\nz8 |")
        problems = scorecheck.check(path)["problems"]
        self.assertEqual(problems, [
            "DK (drums): bar 1 is 4.5 beats instead of 4 (an eighth note too long); from here on this voice plays 0.250 s late",
            "the score runs 6.250 s and the timeline 4 s: om sound will warn and fade the end out",
            "nothing pins the score to the picture: no !mark! in it matches a scene label, "
            "so om starts the whole score 50 ms after the first frame",
        ], problems)
        # the same bar without the slash that makes the note a sixteenth: a dotted eighth too long
        path = self.page(music="V:DK\n^F,,^F,, [D,,^F,,]^F,, A,,/A,, A,,/A,, D,,/D,,/D,,/D,, | z8 | z8 |")
        self.assertIn("bar 1 is 4.75 beats instead of 4 (a dotted eighth note too long)", scorecheck.check(path)["problems"][0])

    def test_a_bar_one_eighth_too_short_is_found(self):
        path = self.page(music="V:DK\nC,,2 C,,2 C,,3 |\nz8 |\nz8 |")
        problems = scorecheck.check(path)["problems"]
        self.assertTrue(any("bar 1 is 3.5 beats instead of 4 (an eighth note too short); from here on this voice plays 0.250 s early" in p for p in problems), problems)

    def test_a_voice_that_stops_early_is_reported(self):
        path = self.page(music="V:PLK\n!mark:hook! E2 A B c2 z2 |\nV:DK\nC,,2 C,,2 C,,2 C,,2 | z8 | z8 |")
        problems = scorecheck.check(path)["problems"]
        self.assertTrue(any("PLK ends 4.000 s before the other voices" in p for p in problems), problems)

    def test_a_mark_needs_its_label_and_the_tempo_needs_to_agree(self):
        path = self.page(music="V:PLK\n!mark:hook! E2 z6 | !mark:turn! B2 z6 |", extra_labels=".addLabel('scene:later', B(4))", bpm=128)
        problems = scorecheck.check(path)["problems"]
        self.assertIn("!mark:turn! has no scene:turn label, so it is not lined up with the picture", problems)
        self.assertIn("the score's tempo is 120 bpm and OM.music declares 128", problems)
        notes = scorecheck.check(path)["notes"]
        self.assertIn("scene:later has no !mark:later!: the music flows over this cut", notes)

    def test_a_score_longer_than_the_timeline_is_reported(self):
        problems = scorecheck.check(self.page(duration=3))["problems"]
        self.assertIn("the score runs 4.000 s and the timeline 3 s: om sound will warn and fade the end out", problems)

    def test_a_score_a_little_longer_than_the_timeline_is_left_alone(self):
        self.assertEqual(scorecheck.check(self.page(duration=3.8))["problems"], [])

    def test_note_values_add_up_like_om_counts_them(self):
        # One voice, four bars, each written with a different device and each exactly four beats.
        path = self.page(music="V:X\n(3cde (3cde z2 z2 | [CEG]2 [CEG]2 z4 | C3/2 D/ E// F z// z/ z4 | [M:2/4] z4 | [M:4/4] Z2 |",
                        duration=11, extra_labels="", bpm=120)
        report = scorecheck.check(path)
        self.assertEqual([p for p in report["problems"] if "bar" in p], [])
        self.assertEqual((report["bars"], report["seconds"]), (6, 11.0))

    def test_a_bar_that_is_wrong_after_a_multi_bar_rest_is_still_found(self):
        path = self.page(music="V:X\nZ4 | C2 C2 C2 |\nz8 |", duration=10)
        problems = scorecheck.check(path)["problems"]
        self.assertTrue(any("bar 5 is 3 beats instead of 4 (a quarter note too short)" in p for p in problems), problems)

    def test_a_bare_abc_file_needs_no_labels(self):
        path = os.path.join(self.dir, "cue.abc")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("X:1\nT:bare\nM:4/4\nL:1/8\nQ:1/4=120\nK:Am\nV:PLK inst=synpluck\nE2 A B c2 z2 | B2 z6 |\n")
        report = scorecheck.check(path)
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["title"], "bare")

    def test_offsets_are_named_in_note_values_and_grouped_in_runs(self):
        self.assertEqual(scorecheck.shift(0.25, 0.5), "+250 ms (an eighth note late)")
        self.assertEqual(scorecheck.shift(-0.125, 0.5), "-125 ms (a sixteenth note early)")
        self.assertEqual(scorecheck.shift(0.07, 0.5), "+70 ms")  # not a note value: the milliseconds alone
        # bars next to each other that are off by about the same are one run; a rest bar between them does not break it
        self.assertEqual(scorecheck.runs({2: 0.25, 3: 0.25, 6: 0.25, 8: 0.5}), [(2, 3, 0.25), (6, 6, 0.25), (8, 8, 0.5)])
        self.assertAlmostEqual(scorecheck.tolerance(0.5), 0.036)  # 20 ms and 3.2 % of a beat at 120 bpm

    def test_the_exit_status_says_whether_to_stop(self):
        clean, broken = self.page(), self.page(music="V:X\nC2 C2 C2 |\nz8 |", name="broken.html")
        script = os.path.join(HERE, "..", "scripts", "scorecheck.py")
        self.assertEqual(subprocess.run([sys.executable, script, clean], capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run([sys.executable, script, broken], capture_output=True).returncode, 1)


class EngineTest(PageCase):
    """--engine asks om's own parser where it puts every note, and holds that against the bar lines."""

    def setUp(self):
        super().setUp()
        if not (scorecheck.engine_lib() and shutil.which("node")):
            self.skipTest("om and node are not installed")

    def test_om_agrees_with_the_checker_on_a_sound_page(self):
        report = scorecheck.check(self.page(), engine=True)
        self.assertEqual(report["problems"], [])
        self.assertRegex(report["engine"], r"^om [\d.]+ reads \d+ notes as this checker does and puts every bar within \d+ ms of its bar line$")

    def test_the_engine_shows_where_a_late_voice_plays(self):
        # the second bar has half a beat too many: the checker says so, and om's own plan shows the third bar late
        path = self.page(music="V:DK inst=drums kit=808\n!mark:hook! C,,2 C,,2 C,,2 C,,2 | !mark:end! C,,2 C,,2 C,,2 C,,2 C,, | "
                              "C,,2 C,,2 C,,2 C,,2 |", duration=6.5)
        report = scorecheck.check(path, engine=True)
        self.assertIn("DK (drums): bar 2 is 4.5 beats instead of 4 (an eighth note too long); from here on this voice plays 0.250 s late",
                      report["problems"])
        self.assertEqual([p for p in report["problems"] if "om plays" in p], ["DK (drums): om plays bar 3 +250 ms (an eighth note late)"])

    def test_a_score_nothing_pins_is_said_once(self):
        unpinned = scorecheck.check(self.page(music="V:PLK inst=synpluck\nE2 z6 | E2 z6 |"), engine=True)
        self.assertEqual(unpinned["problems"], [PINNED])
        self.assertIn("nothing pins the score to the picture", unpinned["engine"])
        one_mark = scorecheck.check(self.page(music="V:PLK inst=synpluck\n!mark:hook! E2 z6 | E2 z6 |"), engine=True)
        self.assertEqual(one_mark["problems"], [])  # one mark at the first bar is enough to hold the score
        self.assertIn("puts every bar within", one_mark["engine"])


class TemplateTest(unittest.TestCase):
    """The skill's own score template is the sample every film starts from."""

    def test_the_template_is_clean(self):
        report = scorecheck.check(os.path.join(HERE, "..", "templates", "sound-score.html"))
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["bars"], 8)

    def test_breaking_the_template_is_noticed(self):
        template = pathlib.Path(HERE, "..", "templates", "sound-score.html").read_text(encoding="utf-8")
        broken = template.replace("A,,/A,,/ A,,/A,,/", "A,,/A,, A,,/A,,", 1)
        self.assertNotEqual(broken, template)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "index.html")
            pathlib.Path(path).write_text(broken, encoding="utf-8")
            problems = scorecheck.check(path)["problems"]
        self.assertTrue(any("DR (drums): bar 3 is 4.5 beats instead of 4 (an eighth note too long)" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()

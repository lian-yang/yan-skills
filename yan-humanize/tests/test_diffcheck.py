#!/usr/bin/env python3
"""diffcheck.py 的回归测试：python3 tests/test_diffcheck.py，或在技能目录下 python3 -m unittest discover -s tests。

每一类要守住的东西，用一个「被改坏了」的改后稿验证它查得出来，再确认正常的改写不会被拦。
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "diffcheck.py")

spec = importlib.util.spec_from_file_location("diffcheck", SCRIPT)
diffcheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diffcheck)


def rep(before, after):
    return diffcheck.compare(before, after)


def row(report, name):
    return next(r for r in report["protect"] if r[0] == name)


def flags(report):
    return " | ".join(report["flags"])


class Protect(unittest.TestCase):
    def test_identical_files_pass(self):
        text = "试用 30 天，价格 99 元。\n\n详见 `npm install` 和 [文档](https://example.com/a)。\n"
        r = rep(text, text)
        self.assertEqual(r["hunks"], [])
        self.assertEqual(r["blocking"], [])
        self.assertEqual(r["share"], 0)
        self.assertEqual(r["ratio"], 1)

    def test_dropped_and_added_numbers_block(self):
        r = rep("试用 30 天，价格 99 元。", "试用期一个月，现在便宜了 20%。")
        self.assertEqual(row(r, "数字")[3:], (["30", "99"], ["20%"]))
        self.assertEqual([b[0] for b in r["blocking"]], ["数字"])

    def test_fullwidth_digits_count_as_numbers(self):
        r = rep("全年３００天营业。", "全年营业。")
        self.assertEqual(row(r, "数字")[3], ["300"])

    def test_link_code_heading_quote_title_and_name(self):
        before = ("## 价格\n\n他说\"不退不换\"。\n\n《清单》里写的是 5 年。\n\n用 Claude Code 跑。\n\n"
                  "见 [文档](https://example.com/docs)。\n\n```sh\nnpm install -g x\n```\n\n行内是 `YAN=1`。\n")
        after = "## 价格\n\n他说不退不换。\n\n清单里写的是 5 年。\n\n用它跑。\n\n行内是 `YAN=2`。\n"
        r = rep(before, after)
        self.assertEqual(row(r, "链接")[3:], (["https://example.com/docs"], []))
        self.assertEqual(row(r, "代码块")[3], ["npm install -g x"])
        self.assertEqual(row(r, "行内代码")[3:], (["`YAN=1`"], ["`YAN=2`"]))
        self.assertEqual(row(r, "小标题")[3:], ([], []))
        self.assertEqual(row(r, "引号里的话")[3], ["不退不换"])
        self.assertEqual(row(r, "书名")[3], ["清单"])
        self.assertEqual(row(r, "专名")[3], ["Claude Code"])
        self.assertEqual([b[0] for b in r["blocking"]], ["链接", "链接文字与目标", "代码块", "行内代码", "专名", "引号里的话", "书名"])

    def test_same_destinations_with_swapped_link_text_block(self):
        before = "[查看条件](/guide) 和 [提交申请](/apply)"
        after = "[查看条件](/apply) 和 [提交申请](/guide)"
        r = rep(before, after)
        self.assertEqual(row(r, "链接")[3:], ([], []))
        self.assertEqual([b[0] for b in r["blocking"]], ["链接文字与目标"])

    def test_moving_intact_links_passes(self):
        a, b = "[查看条件](https://example.com/info)\n\n", "[提交申请](#apply)\n\n"
        self.assertEqual(rep(a + b, b + a)["blocking"], [])

    def test_rewording_link_with_unchanged_target_blocks(self):
        before = "[查看条件](https://example.com/info)"
        after = "[立即申请](https://example.com/info)"
        self.assertEqual(rep(before, after)["blocking"], [("链接文字与目标", [before], [after])])

    def test_numbers_inside_untouched_code_are_not_double_reported(self):
        before = "预算 5 万。\n\n```\nwait 5000\n```\n"
        r = rep(before, before.replace("预算 5 万。", "预算五万。"))
        self.assertEqual(row(r, "数字")[3], ["5"])

    def test_moved_paragraph_is_not_a_loss(self):
        a, b = "第一段有 3 个人。\n\n", "第二段有 4 个人。\n\n"
        r = rep(a + b, b + a)
        self.assertEqual(row(r, "数字")[3:], ([], []))
        self.assertEqual(r["blocking"], [])

    def test_front_matter_and_structure_counts(self):
        before = "---\ntitle: 甲\n---\n\n| a | b |\n| - | - |\n\n- 一\n- 二\n"
        r = rep(before, "---\ntitle: 乙\n---\n\n- 一\n")
        self.assertEqual([b[0] for b in r["blocking"]], ["front matter"])
        self.assertEqual((row(r, "表格行")[1:3], row(r, "列表项")[1:3]), ((2, 0), (2, 1)))


class Markers(unittest.TestCase):
    def test_dropped_hedge_and_negation_are_visible(self):
        r = rep("这项政策可能不会影响结果。", "这项政策影响结果。")
        self.assertEqual(r["markers"][0]["限定"] - r["markers"][1]["限定"], 1)
        self.assertEqual(r["markers"][0]["否定"] - r["markers"][1]["否定"], 1)

    def test_english_markers(self):
        r = rep("This may not work for every team.", "This will work for every team.")
        self.assertGreater(r["markers"][0]["限定"], r["markers"][1]["限定"])
        self.assertGreater(r["markers"][0]["否定"], r["markers"][1]["否定"])
        self.assertGreater(r["markers"][1]["绝对"], r["markers"][0]["绝对"])


class Reroute(unittest.TestCase):
    def test_dash_to_semicolon_and_colon(self):
        r = rep("新政策——没有预告——影响数千人。\n\n答案——专注。", "新政策；没有预告；影响数千人。\n\n答案：专注。")
        self.assertIn("分号", flags(r))
        self.assertIn("冒号", flags(r))

    def test_fragments(self):
        r = rep("已经修好，测试也全部通过，文档也更新了，日志也补上了。", "已修，测过，绿。快，准，稳。好，很好，非常好。")
        self.assertIn("短句碎片", flags(r))

    def test_no_flag_when_nothing_moved(self):
        r = rep("他周三来的；周四走的。", "他周三来，周四走。")
        self.assertNotIn("破折号", flags(r))


class Size(unittest.TestCase):
    def test_longer_output_and_big_edit_are_flagged(self):
        before = "工具很好用。" * 40
        after = ("工具很好用，同事都在用，反馈也不错，上线三天就有两千人试用，客服也收到了几十封感谢信，大家普遍认为它节省时间。" * 2) * 4
        r = rep(before, after)
        self.assertIn("长了", flags(r))
        self.assertIn("这是重写", flags(r))
        self.assertGreater(r["ratio"], diffcheck.LONG_TOLERANCE)
        self.assertGreaterEqual(r["share"], diffcheck.OVER_EDIT)

    def test_ordinary_edit_is_not_flagged(self):
        r = rep("先说结论：工具很好用，同事都在用。", "工具很好用，同事都在用。")
        self.assertEqual(r["flags"], [])


class Hunks(unittest.TestCase):
    def test_hunks_carry_line_old_new_and_context(self):
        before = "第一行不动。\n\n不是冰箱的容量，而是你把它放在了哪层。\n\n第三行不动。\n"
        after = "第一行不动。\n\n冰箱容量决定不了你找不找得到，决定的是你把它放在了哪层。\n\n第三行不动。\n"
        r = rep(before, after)
        self.assertEqual(len(r["hunks"]), 1)
        h = r["hunks"][0]
        self.assertEqual(h["line"], 3)
        self.assertIn("不是冰箱的容量", h["old"])
        self.assertIn("冰箱容量决定不了", h["new"])
        self.assertLess(h["removed"], len(h["old"]))  # 并进来的没动的字不算进增删
        before_ctx, after_ctx = h["ctx"].split("⟨…⟩")
        self.assertEqual(before_ctx, "")  # 改动从段首开始
        self.assertIn("你把它放在了哪", after_ctx)

    def test_deleted_and_added_paragraphs(self):
        r = rep("甲段。\n\n要删的一段。\n\n丙段。", "甲段。\n\n丙段。\n\n新增的一段。")
        self.assertEqual(sorted([(h["line"], h["removed"] > 0, h["added"] > 0) for h in r["hunks"]], key=str),
                         sorted([(3, True, False), (None, False, True)], key=str))

    def test_nearby_edits_merge_into_one_hunk(self):
        r = rep("这不是效率问题，而是流程问题。", "问题出在流程上。")
        self.assertEqual(len(r["hunks"]), 1)


class Cli(unittest.TestCase):
    def run_cli(self, before, after, *extra):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            b, a = os.path.join(tmp, "改前.md"), os.path.join(tmp, "改后.md")
            with open(b, "w", encoding="utf-8") as fh:
                fh.write(before)
            with open(a, "w", encoding="utf-8") as fh:
                fh.write(after)
            with contextlib.redirect_stdout(out):
                code = diffcheck.main([b, a] + list(extra))
        return code, out.getvalue()

    def test_exit_code_and_report(self):
        code, out = self.run_cli("试用 30 天。\n", "试用期一个月。\n")
        self.assertEqual(code, 1)
        self.assertIn("少了 1：「30」", out)
        self.assertIn("退出码 1", out)
        code, out = self.run_cli("先说结论：很好用。\n", "很好用。\n")
        self.assertEqual(code, 0)
        self.assertIn("逐处改动（共 1 处", out)
        self.assertIn("「先说结论：」→「」", out)
        code, out = self.run_cli("一样的。\n", "一样的。\n")
        self.assertEqual(code, 0)
        self.assertIn("两份文件一样", out)

    def test_json(self):
        _code, out = self.run_cli("试用 30 天。\n", "试用 30 天。\n", "--json")
        data = json.loads(out)
        self.assertEqual(sorted(data), ["blocking", "flags", "hunks", "markers", "protect", "punct", "ratio", "share", "units"])


if __name__ == "__main__":
    unittest.main()

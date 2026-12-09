#!/usr/bin/env python3
"""scan.py 的回归测试：python3 tests/test_scan.py，或在技能目录下 python3 -m unittest discover -s tests。

每条规则用一个该报的片段和一个不该报的片段成对验证：既要查得出来，也不能把正常写法报成问题。
CASES 同时给 upstream_coverage.py 用：它拿每条规则的「该报」片段去跑三个已装的上游脚本，
确认上游都不报，这里的规则才没有和上游重叠。
"""
import contextlib
import importlib.util
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "scan.py")

spec = importlib.util.spec_from_file_location("scan", SCRIPT)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

# (规则 id, 该报的片段, 不该报的片段)
CASES = [
    ("chat-wrapper", "以下是修改后的版本，请直接复制使用。\n", "以下是本周的值班安排。\n"),
    ("chat-wrapper", "如果你还需要我继续调整，请告诉我。\n", "值班表每周一更新一次。\n"),
    ("en-residue", "Here's the revised version of the intro.\n", "Here is the map of the area.\n"),
    ("ai-tracking", "详见 https://example.com/report?utm_source=chatgpt.com\n", "详见 https://example.com/report?utm_source=newsletter\n"),
    ("placeholder", "本次活动由 [公司名] 冠名赞助。\n", "本次活动由星桥公司冠名赞助。\n"),
    ("placeholder", "预算大约是 XX万元。\n", "预算大约是 3000 万元。\n"),
    ("strawman", "很多人以为缓存越久越好，其实不然。\n", "问卷里有 14 位用户认为新界面更好用。\n"),
    ("strawman", "别误会，我没有否定它的意思。\n", "它有用，但还不够。\n"),
    ("en-strawman", "Some might say the delay is acceptable.\n", "Priya said the delay is acceptable.\n"),
    ("preemptive-clarify", "这组数字并不意味着方案已经成熟。\n", "这组数字说明方案还有风险。\n"),
    ("tour-guide", "接下来我们来看看三种方案。\n\n下面我来逐一分析成本。\n", "接下来是三种方案的成本对比。\n"),
    ("en-run-up", "Let's break it down.\n\nHere's what you need to know.\n", "The cache has three layers.\n"),
    ("essence-claim", "真正致命的是团队的响应太慢。\n", "团队的响应太慢。\n"),
    ("essence-claim", "归根结底，这是激励问题。\n", "这是激励问题。\n"),
    ("lesson-closer", "他把每个环节都量了一遍。\n\n这才是真正的关键。\n", "关键在第三步的校验。\n"),
    ("en-closer", "The cache cut load by half. That's the real win.\n", "The cache cut load by half.\n"),
    ("generic-uplift", "让我们拭目以待。\n", "团队计划周五继续测试。\n"),
    ("generic-uplift", "AI 必将改变每一个行业。\n", "仓库客服先用上了 AI 回复。\n"),
    ("fake-candor", "说实话，我也没想到。\n\n有趣的是，它没报错。\n\n这背后其实有原因。\n", "说实话，我也没想到。\n"),
    ("en-fake-candor", "Let's be honest, it works.\n\nIf I'm being honest, it's slow.\n\nTo be fair, it's new.\n", "Let's be honest: it works.\n"),
    ("fake-reveal", "看似简单的改动，其实动到了权限。\n", "这次事故的原因是一次配置变更。\n"),
    ("fake-reveal", "这次事故的背后其实是一次配置变更。\n", "这次事故来自一次配置变更。\n"),
    ("contrast-split", "这不是效率问题。这是流程问题。\n", "问题出在流程上，效率只是最先暴露的部分。\n"),
    ("contrast-split", "工具不重要，重要的是流程。\n", "流程比工具更要紧。\n"),
    ("inflated-significance", "这次合作标志着公司迈入了新的发展阶段。\n", "两家公司周三签了三年的合作协议。\n"),
    ("en-inflated", "The launch is a testament to the team's resilience.\n", "The launch took four months.\n"),
    ("vague-authority", "最新研究表明远程办公效率更高。\n", "那项 1.6 万人样本的研究发现远程办公效率略高。\n"),
    ("en-vague-authority", "Experts say the merger will close by June.\n", "Bloomberg reported that the merger will close by June.\n"),
    ("slogan-phrase", "这款产品重新定义了协作体验。\n", "这款产品让三个人能同时改一份表格。\n"),
    ("adj-stack", "新版强大又灵活又可靠。\n", "新版快了 40%，支持离线编辑。\n"),
    ("nominalize", "我们对方案进行了评估。\n", "我们评估了方案。\n"),
    ("de-chain", "这是一个十亿参数的开源小模型的微调的完整方案。\n", "这是一套完整的微调方案，适用于十亿参数的开源小模型。\n"),
    ("labeled-list", "- **速度：** 快了三倍\n- **成本：** 降了一半\n- **安全：** 通过审计\n", "- **速度：** 快了三倍\n- **成本：** 降了一半\n"),
    ("list-wall", "- 一\n- 二\n- 三\n- 四\n- 五\n- 六\n- 七\n- 八\n正文只有这一行。\n", "- 一\n- 二\n- 三\n- 四\n\n正文第一行。\n\n正文第二行。\n\n正文第三行。\n\n正文第四行。\n\n正文第五行。\n"),
    ("rule-before-heading", "## 一\n\n---\n\n正文\n\n---\n\n## 二\n", "## 一\n\n正文\n\n## 二\n"),
    ("telegraphic", "已修，测过，绿。\n", "已经修好，测试也全部通过。\n"),
    ("en-fragment-run", "Less clicking. More building. Better living.\n", "You click less and build more.\n"),
    ("en-ing-rider", "Revenue grew 12%, highlighting the resilience of the model.\n", "Revenue grew 12%.\n"),
    ("en-ing-rider", "The team shipped early, ensuring a smooth launch.\n", "The team shipped early and the launch went smoothly.\n"),

    # ---- 每条规则再多验几句。2026-12-09 扩到一百多句后查出三处正则写错、四句漏报 ----
    ("chat-wrapper", "根据您的要求，我对第一节做了调整。\n", "第一节改了三处。\n"),
    ("chat-wrapper", "希望这篇内容对你有所帮助。\n", "这篇内容分三节。\n"),
    ("placeholder", "【待补充：客户案例】\n", "案例见附录二。\n"),
    ("strawman", "有人会说这种做法成本太高。\n", "财务认为这种做法成本太高。\n"),
    ("strawman", "听起来反直觉，但结果就是这样。\n", "结果和预期相反。\n"),
    ("preemptive-clarify", "仍须谨慎解读这一结果。\n", "样本只有 12 人，结果还不稳定。\n"),
    ("tour-guide", "让我们看看第二组数据。\n\n下面我们一起拆解这个问题。\n", "第二组数据见表三。\n\n这个问题分两部分。\n"),
    ("tour-guide", "废话不多说，直接上干货。\n\n接下来我们来看看成本。\n", "先备份，再升级。\n"),
    ("essence-claim", "问题的关键在于执行。\n", "执行拖了三周。\n"),
    ("essence-claim", "问题的本质是信息不对称。\n", "买家不知道车况，卖家知道。\n"),
    ("lesson-closer", "记住：慢就是快。\n", "慢就是快，这是他常说的话。\n"),
    ("lesson-closer", "与君共勉。\n", "下周三继续。\n"),
    ("generic-uplift", "翻开新的篇章。\n", "这一章讲测试。\n"),
    ("generic-uplift", "拥有无限可能。\n", "支持三种部署方式。\n"),
    ("fake-candor", "不得不承认，旧方案更稳。\n\n坦白讲，第一版很粗糙。\n\n说实话，第二版也一样。\n", "旧方案更稳，第一版和第二版都粗糙。\n"),
    ("fake-candor", "这背后其实是资金问题。\n\n有趣的是，账上还有现金。\n\n说真的，没人料到。\n", "问题在资金，账上还有现金，没人料到。\n"),
    ("fake-reveal", "乍一听有道理，其实漏了一个条件。\n", "这个说法漏了一个条件。\n"),
    ("contrast-split", "问题不是预算。真正的问题是没有优先级。\n", "问题在没有优先级，预算够用。\n"),
    ("contrast-split", "所以问题其实不是\"怎么让 AI 记住更多\"。问题是\"怎么在对的时刻把信息递过去\"。\n", "问题是怎么在对的时刻把信息递过去。\n"),
    ("inflated-significance", "这次调整具有重大意义。\n", "这次调整把延迟降了 40%。\n"),
    ("inflated-significance", "双方迈出了坚实的一步。\n", "双方周三签了协议。\n"),
    ("inflated-significance", "公司自此进入了新的发展阶段。\n", "公司今年开始做海外市场。\n"),
    ("vague-authority", "据专家介绍，这种做法更省电。\n", "据清华大学的张明介绍，这种做法更省电。\n"),
    ("vague-authority", "业内人士透露，订单已经排到明年。\n", "公司的公告说订单排到了明年。\n"),
    ("slogan-phrase", "为中小企业插上腾飞的翅膀。\n", "小团队也能用这套工具。\n"),
    ("slogan-phrase", "开启无限可能。\n", "支持导出 CSV 和 JSON。\n"),
    ("adj-stack", "界面美观而且易用而且高效。\n", "界面少了两个弹窗。\n"),
    ("nominalize", "团队对流程进行了全面的梳理。\n", "团队全面梳理了流程。\n"),
    ("telegraphic", "先做。再改。别等。\n", "先做出第一版，再根据反馈改。\n"),
    ("en-residue", "Would you like me to continue?\n", "The train continues to the terminal.\n"),
    ("en-strawman", "One might be tempted to keep the old schema.\n", "Priya kept the old schema.\n"),
    ("en-strawman", "Don't get me wrong, the old version worked.\n", "The old version worked.\n"),
    ("en-run-up", "The best part?\n\nWithout further ado, the results.\n", "The best part is the last chapter.\n\nThe results follow.\n"),
    ("en-closer", "And that's why it matters.\n", "The bottom line fell by 4%.\n"),
    ("en-closer", "It's a sobering reminder that caches expire.\n", "The cache expired at noon.\n"),
    ("en-fake-candor", "Spoiler: it didn't work.\n\nFull disclosure: I wrote the library.\n\nHonestly, the docs are thin.\n", "Spoiler: the butler did it.\n"),
    ("en-inflated", "It plays a key role in the stack.\n", "It sits between the cache and the database.\n"),
    ("en-inflated", "The city boasts a large harbor.\n", "The city has a large harbor.\n"),
    ("en-vague-authority", "Studies show that remote work is productive.\n", "A Stanford study of 16,000 workers found small gains.\n"),
    ("en-fragment-run", "We build. We test. We ship.\n", "We build, test and ship every week.\n"),

    # ---- 下面几组「不该报」写的是上游已经在报的写法，或者本来就不是问题的写法 ----
    # 四字并列是排比，lieflat 的实测说宽口径的排比没有区分力；电报体只查三个字以内的碎片
    ("telegraphic", "已修，测过，绿。\n", "提升效率，降低成本，优化体验。\n"),
    # 「底层逻辑」check.py 当黑话提示
    ("essence-claim", "归根结底，这是激励问题。\n", "底层逻辑是先获客再变现。\n"),
    # 「未来可期」check.py 和 tone_lint.py 都在查
    ("generic-uplift", "让我们拭目以待。\n", "未来可期。\n"),
    # 「为……奠定了坚实的基础」tone_lint.py 在查
    ("inflated-significance", "双方迈出了坚实的一步。\n", "这次调整为后续增长奠定了坚实的基础。\n"),
    # 「大量研究显示」tone_lint.py 在查
    ("vague-authority", "最新研究表明远程办公效率更高。\n", "大量研究显示，久坐和腰痛相关。\n"),
    # 「表面……实际上」check.py 当翻案腔硬禁
    ("fake-reveal", "这次事故的背后其实是一次配置变更。\n", "表面上一切正常，实际上已经超时。\n"),
    # 「The bottom line:」是 check.py 英文规则里的提示性冒号（硬禁）
    ("en-closer", "It's a sobering reminder that caches expire.\n", "The bottom line: ship less.\n"),
    # 「powerful」是 check.py 英文规则里的空泛形容词
    ("en-closer", "It's a sobering reminder that caches expire.\n", "It's a powerful tool for small teams.\n"),
]


def ids_of(text):
    _meta, hits = scan.scan(text)
    return {h["id"] for h in hits}


class Scan(unittest.TestCase):
    def test_each_rule_flags_its_bad_sample(self):
        for rid, bad, _good in CASES:
            with self.subTest(rule=rid, text=bad[:30]):
                self.assertIn(rid, ids_of(bad))

    def test_each_rule_leaves_its_good_sample_alone(self):
        for rid, _bad, good in CASES:
            with self.subTest(rule=rid, text=good[:30]):
                self.assertNotIn(rid, ids_of(good))

    def test_every_rule_has_a_case(self):
        self.assertEqual({r["id"] for r in scan.RULES}, {c[0] for c in CASES})

    def test_hits_carry_line_numbers(self):
        text = "正文一行。\n\n很多人以为缓存越久越好。\n"
        hits = [h for h in scan.scan(text)[1] if h["id"] == "strawman"]
        self.assertEqual([(h["line"], h["excerpt"]) for h in hits], [(3, "很多人以为缓存越久越好。")])

    def test_code_quotes_headings_and_links_are_skipped(self):
        text = ("---\ntitle: 很多人以为这样没问题\n---\n\n"
                "## 很多人以为小标题也算\n\n"
                "> 很多人以为引用里的话要改。\n\n"
                "`很多人以为代码里也要改` 正文。\n\n"
                "[链接文字是给读者看的](https://example.com/很多人以为)\n")
        self.assertEqual(ids_of(text), set())

    def test_para_end_rule_needs_the_paragraph_to_end_there(self):
        self.assertNotIn("lesson-closer", ids_of("这才是关键，不过还有第二步。\n"))
        self.assertIn("lesson-closer", ids_of("量了一遍。\n\n这才是关键。\n"))

    def test_english_rules_only_run_on_english_lines(self):
        self.assertNotIn("en-residue", ids_of("这一行的中文是：Here's the revised version。\n"))

    def test_counter_rules_need_their_threshold(self):
        two = "- **速度：** 快了\n- **成本：** 降了\n- 普通的一条\n"
        self.assertNotIn("labeled-list", ids_of(two))
        self.assertNotIn("rule-before-heading", ids_of("## 一\n\n---\n\n正文\n"))

    def test_same_line_is_reported_once(self):
        text = "归根结底，这是激励问题，本质上来讲，是一次博弈。\n"
        hits = [h for h in scan.scan(text)[1] if h["id"] == "essence-claim"]
        self.assertEqual([(h["line"], h["n"]) for h in hits], [(1, 2)])
        self.assertEqual(hits[0]["excerpt"], text.strip())

    def test_threshold_counts_lines(self):
        three_lines = "说实话，一。\n\n说实话，二。\n\n说实话，三。\n"
        self.assertIn("fake-candor", ids_of(three_lines))
        self.assertNotIn("fake-candor", ids_of(three_lines.replace("\n\n", " ")))

    def test_clean_text_reports_nothing(self):
        clean = ("2025 年 3 月接口升级后，旧版客户端无法继续登录。\n\n"
                 "清华大学发布的报告显示，样本中的响应时间缩短了 12%。\n\n"
                 "这项政策可能影响结果。\n\nThe cache has three layers. Each one expires on its own.\n")
        self.assertEqual(ids_of(clean), set())

    def run_cli(self, argv, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            sys.stdin, saved = io.StringIO(stdin), sys.stdin
            try:
                scan.main(argv)
            finally:
                sys.stdin = saved
        return out.getvalue()

    def test_cli_text_and_json(self):
        text = "很多人以为缓存越久越好。\n"
        out = self.run_cli(["-"], text)
        self.assertIn("假想敌 1 处", out)
        self.assertIn("共 1 处，1 类", out)
        out = self.run_cli(["-", "--json"], text)
        self.assertIn('"id": "strawman"', out)
        self.assertIn('"line": 1', out)
        self.assertIn("先立了一个没人提出过的看法", out)

    def test_cli_clean_and_max(self):
        self.assertIn("没有命中", self.run_cli(["-"], "今天周三，值班的是小林。\n"))
        text = "归根结底，一。\n\n归根结底，二。\n\n归根结底，三。\n"
        self.assertIn("另有 2 处", self.run_cli(["-", "--max", "1"], text))


if __name__ == "__main__":
    unittest.main()

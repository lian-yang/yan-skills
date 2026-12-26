#!/usr/bin/env python3
"""改前改后核对：拿机械查得出来的部分，代替「我觉得没丢东西」。

用法：
  python3 diffcheck.py 改前.md 改后.md            # 人读的报告
  python3 diffcheck.py 改前.md 改后.md --json     # 机器可读（含全部逐处改动）
  python3 diffcheck.py 改前.md 改后.md --max 40   # 逐处改动最多列 40 处

只读：只读这两个文件，不改任何东西。
核对五样：
  保护项   数字、链接、Markdown 行内链接的文字与目标配对、代码、小标题、front matter、专名、引号里的话、书名有没有少、有没有多出来
  限定     否定、限定、绝对化的说法各有多少，少了要查是不是被顺手删了
  搬家     破折号少了分号多了这类「换了个符号」的改法
  改动面   原文里有多大比例的字被动过，成稿有没有变长（两百字以内的短文只看长度）
  逐处改动 每一处改了什么，用来和改前清单对账
保护项有变化时退出码为 1。它只说明有变化，不说明变化是错的：清单里批准过的删改说得清来源，
说不清的改回去。意思有没有变、该删的套话删干净没有，脚本查不了，要对着逐处改动自己读。
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scan import HEADING, HAN, INLINE_CODE, FENCE, LINK_TARGET, visible_lines  # noqa: E402

BODY_KINDS = ("prose", "list", "table", "heading")
LONG_TOLERANCE = 1.25   # 成稿长度超过原稿的这个倍数，多出来的多半是编的（write 的线）
BIG_EDIT = 0.20         # 作者自己写的稿子，两成以上的字被动过就该回头看
OVER_EDIT = 0.50        # 过半文字被改写：这不是去 AI 味，是重写
SHORT = 200             # 两百字以内的短文不算改动面：删一句套话就占两三成

MARKERS = {
    "否定": r"不|没|\b(?:not|no|never|without|neither|nor|cannot|n't)\b",
    "限定": (r"可能|或许|也许|大概|大约|通常|一般|往往|有时|部分|有些|据称|据说|据报道|似乎|好像|恐怕|倾向于|大致|至多|最多|至少|不超过|不到"
             r"|\b(?:may|might|could|can|possibly|perhaps|likely|typically|usually|often|sometimes|some|about|approximately|suggests?|appears?|seems?|estimates?|reported(?:ly)?|allegedly|up to|as many as)\b"),
    "绝对": (r"一定会|一定能|必将|势必|必然|必须|所有|每个|全部|完全|从不|永远|始终|绝对|毫无|确保|保证|从未|永不|百分之百|100%"
             r"|\b(?:will|always|never|all|every|none|guarantee[sd]?|prove[sdn]?|proved|definitely|certainly|must)\b"),
}

SENTENCE_STARTERS = set("""The This That It We You I A An In On If But And For With When Here There They He She As At By From
To Of After Before So Now Then What Why How Let Each One Two Three Most Some Many Where While Because Although Since
Our Its These Those It's There's Here's My Your His Her Their Not Yes No If""".split())


# ---------------- 文本准备 ----------------

def body_text(text):
    """正文、列表、表格和小标题拼起来；代码块、front matter、引用块、行内代码和网址都不算。"""
    return "\n".join(body for _no, _raw, body, kind in visible_lines(text) if kind in BODY_KINDS)


def body_chars(text):
    return len(re.sub(r"\s+", "", body_text(text)))


def count_units(text):
    """中文按汉字计，英文按词计，取多的那个。"""
    han = len(HAN.findall(text))
    words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text))
    return han, words, "汉字" if han >= words else "词"


def fullwidth(s):
    return s.translate(str.maketrans("０１２３４５６７８９％．，", "0123456789%.,"))


# ---------------- 保护项 ----------------

def fenced(raw):
    """围栏代码块的内容，按出现顺序。"""
    out, cur, inside = [], [], False
    for line in raw.splitlines():
        if FENCE.match(line.strip()):
            if inside:
                out.append("\n".join(cur))
                cur = []
            inside = not inside
            continue
        if inside:
            cur.append(line)
    return out


def links(raw):
    found = re.findall(r"https?://[^\s)>\]\"'）】]+", raw)
    found += re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", raw)
    # Markdown 链接的目标只收相对路径和锚点，网址上面已经收过一遍
    found += [t for t in re.findall(r"\]\(\s*([^)\s]+)", raw) if not t.startswith("http")]
    return found


def labeled_links(raw):
    """整条比较简单的 [文字](目标)，以免两个网址都还在却指反了。"""
    return [m.group() for m in LINK_TARGET.finditer(raw) if not m.group().startswith("!")]


def names(body):
    """外文专名和术语：带数字、带大写字母（首字母除外）、或者首字母大写又不是常见句首词的词。"""
    out = []
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9.\-]*(?:[ \u2019'][A-Z][A-Za-z0-9.\-]+)*", body):
        if any(ch.isdigit() for ch in tok) or any(ch.isupper() for ch in tok[1:]) or (tok[0].isupper() and tok not in SENTENCE_STARTERS):
            out.append(tok)
    return out


def quoted(body):
    found = []
    for a, b in (('"', '"'), ("“", "”"), ("「", "」"), ("『", "』"), ("‘", "’")):
        found += [m for m in re.findall(re.escape(a) + r"([^" + re.escape(a + b) + r"\n]{1,300})" + re.escape(b), body)]
    return found


def protect(before, after):
    """逐项比较，返回 [(名称, 改前数, 改后数, 少了的, 多出来的)]。"""
    b_raw, a_raw = before, after
    b_body, a_body = body_text(b_raw), body_text(a_raw)
    rows = []

    def add(name, x, y, fmt=lambda v: v):
        cx, cy = Counter(x), Counter(y)
        missing, extra = [], []
        for k, n in (cx - cy).items():
            missing += [fmt(k)] * n
        for k, n in (cy - cx).items():
            extra += [fmt(k)] * n
        rows.append((name, sum(cx.values()), sum(cy.values()), missing, extra))

    add("数字", re.findall(r"[0-9]+(?:[.,:/\-][0-9]+)*%?", fullwidth(b_body)),
        re.findall(r"[0-9]+(?:[.,:/\-][0-9]+)*%?", fullwidth(a_body)))
    add("链接", links(b_raw), links(a_raw))
    add("链接文字与目标", labeled_links(b_raw), labeled_links(a_raw))
    add("代码块", fenced(b_raw), fenced(a_raw), lambda s: s.strip().splitlines()[0][:40] if s.strip() else "")
    add("行内代码", INLINE_CODE.findall(b_raw), INLINE_CODE.findall(a_raw))
    add("小标题", [m.group(0).strip() for m in HEADING.finditer(b_raw)], [m.group(0).strip() for m in HEADING.finditer(a_raw)],
        lambda s: re.sub(r"^#{1,6}\s+", "", s)[:30])
    add("专名", names(b_body), names(a_body))
    add("引号里的话", quoted(b_body), quoted(a_body), lambda s: s[:30])
    add("书名", re.findall(r"《([^》\n]+)》", b_body), re.findall(r"《([^》\n]+)》", a_body))

    def fm(raw):
        m = re.match(r"\A---\n.*?\n---\n", raw, flags=re.S)
        return m.group(0) if m else ""

    rows.append(("front matter", 1 if fm(b_raw) else 0, 1 if fm(a_raw) else 0,
                 [fm(b_raw)[:40]] if fm(b_raw) != fm(a_raw) else [], []))
    kinds_b = Counter(kind for *_x, kind in visible_lines(b_raw))
    kinds_a = Counter(kind for *_x, kind in visible_lines(a_raw))
    for name, kind in (("表格行", "table"), ("列表项", "list")):
        rows.append((name, kinds_b[kind], kinds_a[kind], [], []))
    return rows


# ---------------- 限定 ----------------

def markers(text):
    body = fullwidth(body_text(text))
    return {name: len(re.findall(pat, body, flags=re.I)) for name, pat in MARKERS.items()}


# ---------------- 搬家 ----------------

def punctuation(text):
    body = body_text(text)
    clauses = [c for c in re.split(r"[，,。！？；、！!?\n]", body) if c.strip()]
    short_zh = sum(1 for c in clauses if 0 < len(HAN.findall(c)) <= 4 and not re.search(r"[A-Za-z]", c))
    short_en = sum(1 for s in re.split(r"[.!?。！？\n]+", body)
                   if 0 < len(re.findall(r"[A-Za-z]+", s)) <= 3 and not HAN.search(s))
    return {
        "破折号": body.count("—") + body.count("–") + len(re.findall(r"\s--\s", body)),
        "分号": body.count("；") + body.count(";"),
        "冒号": body.count("：") + body.count(":"),
        "短碎片": short_zh + short_en,
    }


def rerouted(b, a):
    out = []
    d_dash, d_semi, d_colon, d_short = a["破折号"] - b["破折号"], a["分号"] - b["分号"], a["冒号"] - b["冒号"], a["短碎片"] - b["短碎片"]
    if d_dash < 0 and d_semi > 0:
        out.append("破折号少了 {0} 个，分号多了 {1} 个：可能是把破折号改成了分号。写出两个分句的关系，别换一个符号了事".format(-d_dash, d_semi))
    if d_dash < 0 and d_colon > 0:
        out.append("破折号少了 {0} 个，冒号多了 {1} 个：可能是把破折号改成了「先抛结论再揭晓」的冒号".format(-d_dash, d_colon))
    if d_short >= 3:
        out.append("三四个字的短句碎片多了 {0} 个：可能是把完整的句子砍碎了。补回主语和虚词".format(d_short))
    return out


# ---------------- 逐处改动 ----------------

def blocks(text):
    """按空行切块：[(块文本, 起始行号)]。"""
    out, cur, start = [], [], None
    for no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            if cur:
                out.append(("\n".join(cur), start))
                cur, start = [], None
            continue
        if start is None:
            start = no
        cur.append(line)
    if cur:
        out.append(("\n".join(cur), start))
    return out


def inline(a, b, line, bridge=12, ctx=8):
    """段内的字符级改动。相隔不到十二个字的改动并成一处，读起来才像一句话；增删的字数仍按真实差异计。"""
    if not a:
        return [{"line": None, "old": "", "new": b[:80], "removed": 0, "added": len(b), "ctx": ""}]
    ops = [op for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op[0] != "equal"]
    merged, cur = [], None
    for _tag, i1, i2, j1, j2 in ops:
        if cur and i1 - cur["i2"] <= bridge:
            cur["i2"], cur["j2"] = i2, j2
            cur["removed"] += i2 - i1
            cur["added"] += j2 - j1
        else:
            cur = {"i1": i1, "i2": i2, "j1": j1, "j2": j2, "removed": i2 - i1, "added": j2 - j1}
            merged.append(cur)
    out = []
    for m in merged:
        out.append({"line": line, "old": a[m["i1"]:m["i2"]][:120], "new": b[m["j1"]:m["j2"]][:120],
                    "removed": m["removed"], "added": m["added"],
                    "ctx": a[max(0, m["i1"] - ctx):m["i1"]] + "⟨…⟩" + a[m["i2"]:m["i2"] + ctx]})
    return out


def hunks(before, after):
    b0, b1 = blocks(before), blocks(after)
    sm = difflib.SequenceMatcher(None, [t for t, _ in b0], [t for t, _ in b1], autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace":
            for k in range(max(i2 - i1, j2 - j1)):
                a, b = (b0[i1 + k] if i1 + k < i2 else ("", None)), (b1[j1 + k] if j1 + k < j2 else ("", None))
                out += inline(a[0], b[0], a[1])
        elif tag == "delete":
            out += [dict(h, line=b0[k][1]) for k in range(i1, i2) for h in inline(b0[k][0], "", b0[k][1])]
        else:
            out += [dict(h, line=None) for k in range(j1, j2) for h in inline("", b1[k][0], None)]
    return out


def compare(before, after):
    """返回报告用的字典。"""
    changed = hunks(before, after)
    base = max(1, body_chars(before))
    removed = sum(h["removed"] for h in changed)
    added = sum(h["added"] for h in changed)
    share = round(removed / base, 3)
    hb, wb, ub = count_units(before)
    ha, wa, ua = count_units(after)
    ratio = round((ha / hb) if hb and ua == "汉字" and ha else ((wa / wb) if wb and wa else 1), 3)
    rows = protect(before, after)
    mb, ma = markers(before), markers(after)
    pb, pa = punctuation(before), punctuation(after)
    flags = []
    if ratio > LONG_TOLERANCE:
        flags.append("成稿比原稿长了 {0}%（{1} → {2}）。多出来的很可能是加进去的内容，逐处看是不是原文没有的".format(round((ratio - 1) * 100), hb or wb, ha or wa))
    if base >= SHORT and share >= OVER_EDIT:
        flags.append("{0}% 的原文被动过：这是重写，不是去 AI 味。作者自己写的稿子回到最小改动".format(round(share * 100)))
    elif base >= SHORT and share >= BIG_EDIT:
        flags.append("{0}% 的原文被动过。对作者自己写的稿子偏大，确认每一处都对得上清单".format(round(share * 100)))
    flags += rerouted(pb, pa)
    blocking = [(name, miss, extra) for name, _b, _a, miss, extra in rows if miss or extra]
    return {"units": (ub, hb, ha, wb, wa), "ratio": ratio, "share": share, "hunks": changed,
            "protect": rows, "markers": (mb, ma), "punct": (pb, pa), "flags": flags, "blocking": blocking}


def listed(items, each=22, total=110):
    """少了、多了的项目各截短，一项一对「」。不这样做的话，截断处和下一项会连成一句。"""
    parts = []
    for s in dict.fromkeys(map(str, items)):
        s = s.replace("\n", " ")
        parts.append("「{0}」".format(s if len(s) <= each else s[:each] + "…"))
    text = "、".join(parts)
    return text if len(text) <= total else text[:total] + "…"


def print_human(bname, aname, rep, limit):
    unit, hb, ha, wb, wa = rep["units"]
    n = (hb, ha) if unit == "汉字" else (wb, wa)
    sign = "+" if n[1] >= n[0] else ""
    print("改前改后核对（机械查得出的部分；意思有没有变，对着逐处改动自己读）")
    print()
    print("概况：{0} {1} → {2}（{3}{4}%）；改动面 {5}%；逐处改动 {6} 处".format(
        unit, n[0], n[1], sign, round((rep["ratio"] - 1) * 100), round(rep["share"] * 100), len(rep["hunks"])))
    print()
    print("保护项（少了、多了都要能对上清单里的一条）")
    for name, b, a, miss, extra in rep["protect"]:
        note = ""
        if name == "front matter":
            note = "变了" if miss else "没变"
        else:
            if miss:
                note += " 少了 {0}：{1}".format(len(miss), listed(miss))
            if extra:
                note += " 多了 {0}：{1}".format(len(extra), listed(extra))
            if not note and b != a:
                note = "位置变了，内容没少"
            if not note:
                note = "没变"
        print("  {0}：{1} → {2}，{3}".format(name, b, a, note))
    print()
    print("限定和否定（粗略计数；少了要查是不是被顺手删了，多了要查是不是把话说重了）")
    for name in rep["markers"][0]:
        b, a = rep["markers"][0][name], rep["markers"][1][name]
        print("  {0}：{1} → {2}{3}".format(name, b, a, "" if a == b else "（{0}{1}）".format("+" if a > b else "", a - b)))
    print()
    print("搬家检查")
    for name, b in rep["punct"][0].items():
        print("  {0}：{1} → {2}".format(name, b, rep["punct"][1][name]))
    for f in rep["flags"]:
        print("  ⚠ " + f)
    print()
    if not rep["hunks"]:
        print("逐处改动：两份文件一样。")
    else:
        print("逐处改动（共 {0} 处{1}；每处都要对得上改前清单的一条，对不上的撤回）".format(
            len(rep["hunks"]), "" if len(rep["hunks"]) <= limit else "，只列前 {0} 处，--json 看全部".format(limit)))
        for h in rep["hunks"][:limit]:
            where = "L{0}".format(h["line"]) if h["line"] else "新增"
            print("  {0:<7}{1}  「{2}」→「{3}」".format(where, h["ctx"], h["old"], h["new"]).replace("⟨…⟩", "…"))
    if rep["blocking"]:
        print()
        print("保护项有变化，退出码 1。清单里批准过的删改说得清来源就留，说不清的改回去。")


def main(argv=None):
    ap = argparse.ArgumentParser(description="改前改后的机械核对。")
    ap.add_argument("before", help="改前的文件")
    ap.add_argument("after", help="改后的文件")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--max", type=int, default=40, help="逐处改动最多列出的条数")
    args = ap.parse_args(argv)
    before = Path(args.before).read_text(encoding="utf-8", errors="replace")
    after = Path(args.after).read_text(encoding="utf-8", errors="replace")
    rep = compare(before, after)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1, default=list))
    else:
        print_human(Path(args.before).name, Path(args.after).name, rep, args.max)
    return 1 if rep["blocking"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

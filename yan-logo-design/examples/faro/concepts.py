#!/usr/bin/env python3
"""examples/faro/concepts.py —— 第一轮概念图：三个方向各一张符号、一张横版，用上游的 concept_sheet.py 排成一页。

概念稿只比形，所以全是灰度；坐标不烘焙、允许 transform，定稿以后才由 build.py 生成锁版的主稿。

Usage:
  python3 concepts.py          # 写出 concepts/a-beam-h.svg、b-signal-h.svg 和 concepts.png
"""
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
import build

HERE = os.path.dirname(os.path.abspath(__file__))
CONCEPTS = os.path.join(HERE, "concepts")
UPSTREAM = os.path.expanduser("~/.agents/skills/logo-design/scripts/concept_sheet.py")
ROUNDS = [  # (符号, 名称, 一句话, 符号的左边缘 / 底边 / 原始高度)
    ("a-beam", "光束", "灯是一个点，一束光扫过海面。", (28, 203, 150.16)),
    ("b-signal", "信号", "一圈雷达扫描，中心一点是灯。", (16, 240, 224)),
    ("c-lamp", "灯眼 o", "字标里的 o 就是灯，右上开口射出一束光。", None),
]


def symbol_of(path):
    with open(path, encoding="utf-8") as fh:
        return re.search(r'(<g id="symbol".*?</g>)', fh.read(), re.S).group(1)


def lockup(name, title, left, bottom, height):
    """符号缩到和 f 同高（150），底边落在基线上；右边接转曲的 faro。"""
    far, _ = build.outline("far")
    o, o_report = build.outline("o")
    r = o_report["height"] / 2
    k = 150 / height
    sym = symbol_of(os.path.join(CONCEPTS, f"{name}.svg"))
    sym = sym.replace('<g id="symbol"', f'<g id="symbol" transform="translate(0 153.6) scale({build.fmt(k)}) translate({-left} {-bottom})"')
    width = (256 - 2 * left) * k
    text = (f'<g id="wordmark" transform="translate({build.fmt(width + 40)} 0)" fill="#111111">'
            f'<path id="far" d="{far}"/>'
            f'<path id="o" transform="translate({build.fmt(248)} {build.fmt(o_report["baselineY"] - r)})" d="{o}"/></g>')
    w = width + 40 + 248 + 2 * r
    out = os.path.join(CONCEPTS, f"{name}-h.svg")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {build.fmt(w)} 200" width="{build.fmt(w)}" height="200" '
                 f'role="img" aria-labelledby="title">\n  <title id="title">{title}</title>\n  {sym}\n  {text}\n</svg>\n')
    print(f"wrote concepts/{name}-h.svg")


def main():
    lockups = []
    for name, _, _, box in ROUNDS:
        if box:
            lockup(name, f"Faro — concept {name[0].upper()}, {name[2:]} (lockup)", *box)
        lockups.append(os.path.join(CONCEPTS, f"{name}-h.svg" if box else f"{name}-o.svg"))
    cmd = [sys.executable, UPSTREAM, *[os.path.join(CONCEPTS, f"{n}.svg") for n, _, _, _ in ROUNDS], "--lockups", *lockups,
           "--names", *[n for _, n, _, _ in ROUNDS], "--notes", *[note for _, _, note, _ in ROUNDS],
           "--title", "Faro — 第一轮概念（灰度）", "--subtitle", "三个方向只比形，不比颜色；选定方向以后再配色、建套件。",
           "--recommend", "3", "--greyscale", "--width", "1280", "-o", os.path.join(HERE, "concepts.png")]
    subprocess.run(cmd, check=True)
    os.remove(os.path.join(HERE, "concepts.svg"))   # 上游总会顺带写一份 SVG，样例里只留 PNG
    return 0


if __name__ == "__main__":
    sys.exit(main())

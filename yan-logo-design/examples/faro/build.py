#!/usr/bin/env python3
"""examples/faro/build.py —— 样例的四个主稿（符号、字标、横版、竖版）都从这里出。

先写清构造：圆心、半径、角度、基线；再由这些数生成坐标。改一个半径，四个主稿一起变。
字标里的 far 由 wordmark.swift 用 Avenir Next Medium 转成轮廓；o 不用它转，自己画成右上带一束光的环，
和符号是同一个形。主稿里没有 transform，坐标都是算好的数。

Usage:
  python3 build.py            # 写出 kit/ 下的五个主稿：symbol、app-symbol、wordmark、horizontal、stacked
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.realpath(os.path.join(HERE, "..", ".."))
TEAL, AMBER = "#0F7C80", "#F2B544"   # 环是海水的青，光束是灯的暖黄
FONT, SIZE = "AvenirNext-Medium", 200
GAP = (-75, -45)                      # 光束占的角度：右上方 30°，两条侧边落在 15° 的整数倍上

# 符号主稿（256 网格）：环心在画布中心，外半径 88，内半径 51.9（和 Avenir Next 的 o 一样粗），光束伸到 116
SYMBOL = dict(r=88, r_in=51.9, r_beam=116)


def fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def pt(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def xy(p):
    return f"{fmt(p[0])} {fmt(p[1])}"


def ring(cx, cy, r, r_in, fill=TEAL):
    """带缺口的环。从缺口一侧出发逆时针绕 330°，沿半径进来，再顺时针绕回去。"""
    o_start, o_end = pt(cx, cy, r, GAP[0]), pt(cx, cy, r, GAP[1])
    i_end, i_start = pt(cx, cy, r_in, GAP[1]), pt(cx, cy, r_in, GAP[0])
    return (f'<path id="ring" fill="{fill}" d="M{xy(o_start)} A{fmt(r)} {fmt(r)} 0 1 0 {xy(o_end)} '
            f'L{xy(i_end)} A{fmt(r_in)} {fmt(r_in)} 0 1 1 {xy(i_start)} Z"/>')


def beam(cx, cy, r_in, r_beam, fill=AMBER):
    """从内半径伸出去的那一段光束，两个侧面和环的缺口对齐。"""
    i_start, b_start = pt(cx, cy, r_in, GAP[0]), pt(cx, cy, r_beam, GAP[0])
    b_end, i_end = pt(cx, cy, r_beam, GAP[1]), pt(cx, cy, r_in, GAP[1])
    return (f'<path id="beam" fill="{fill}" d="M{xy(i_start)} L{xy(b_start)} A{fmt(r_beam)} {fmt(r_beam)} 0 0 1 {xy(b_end)} '
            f'L{xy(i_end)} A{fmt(r_in)} {fmt(r_in)} 0 0 0 {xy(i_start)} Z"/>')


def lamp(cx, cy, r, fill=(TEAL, AMBER), group=None):
    """环加光束，按外半径缩放：内半径和光束的长度都跟着外半径走。group 给了就包进 <g id=…>。"""
    k = r / SYMBOL["r"]
    body = f'{ring(cx, cy, r, SYMBOL["r_in"] * k, fill[0])}\n    {beam(cx, cy, SYMBOL["r_in"] * k, SYMBOL["r_beam"] * k, fill[1])}'
    return f'<g id="{group}">\n    {body}\n  </g>' if group else body


def reach(r):
    """光束顶端离环心多远。"""
    return -pt(0, 0, SYMBOL["r_beam"] * r / SYMBOL["r"], GAP[0])[1]


def offset_path(d, dx, dy):
    """把 wordmark.swift 写出来的绝对坐标整体平移。它只用 M、L、Q、C、Z，数字成对出现。"""
    out, nums = [], []

    def flush():
        for i in range(0, len(nums), 2):
            out.append(f"{fmt(nums[i] + dx)} {fmt(nums[i + 1] + dy)}")
        nums.clear()

    for token in re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d):
        if token.isalpha():
            flush()
            out.append(token)
        else:
            nums.append(float(token))
    flush()
    return " ".join(out)


def outline(text):
    """调 wordmark.swift 把一段字转成轮廓，返回 (路径, JSON 报告)。"""
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "w.svg")
        proc = subprocess.run(["swift", os.path.join(SKILL, "scripts", "wordmark.swift"), "--font", FONT, "--text", text,
                               "--size", str(SIZE), "--merge", "--json", "--out", out], capture_output=True, text=True)
        if proc.returncode:
            raise SystemExit(proc.stderr)
        d = re.search(r'\sd="([^"]+)"', open(out, encoding="utf-8").read()).group(1)
        return d, json.loads(proc.stdout)


def wordmark(x0, baseline, fill=(TEAL, AMBER)):
    """far 的轮廓加自己画的 o，左边缘在 x0，基线在 baseline。返回 (标记, 宽度)。"""
    far, far_report = outline("far")
    o, o_report = outline("o")
    r = o_report["height"] / 2                       # o 的外框是 102×100，按高度取半径
    o_left = x0 + 248                                # far 的右边缘到 o 的左边缘：原字距里留的空
    o_cx, o_cy = o_left + r + 0.2, baseline - o_report["baselineY"] + r
    body = (f'<g id="wordmark">\n    <path id="far" fill="{fill[0]}" d="{offset_path(far, x0, baseline - far_report["baselineY"])}"/>\n    '
            f'{lamp(o_cx, o_cy, r, fill)}\n  </g>')
    return body, o_cx + pt(0, 0, SYMBOL["r_beam"] * r / SYMBOL["r"], GAP[1])[0] - x0


def svg(w, h, title, body):
    """画布取整：viewBox 用整数，后面加网格、量留白都省事。"""
    w, h = math.ceil(w), math.ceil(h)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(w)} {fmt(h)}" width="{fmt(w)}" height="{fmt(h)}" role="img" aria-labelledby="title">\n'
            f'  <title id="title">{title}</title>\n{body}\n</svg>\n')


def main():
    kit = os.path.join(HERE, "kit")
    os.makedirs(kit, exist_ok=True)
    margin, r = 24, SYMBOL["r"]
    files = {"faro-symbol-color.svg": svg(256, 256, "Faro symbol", "  " + lamp(128, 128, r, group="symbol"))}
    # App 图标用的符号：环是白的，才能在品牌色的底板上看出来；光束保留暖黄
    files["faro-app-symbol-color.svg"] = svg(256, 256, "Faro app symbol", "  " + lamp(128, 128, r, ("#FFFFFF", AMBER), group="symbol"))

    mark, width = wordmark(margin, margin + 153.6)   # 153.6 是 f 从顶到基线的高
    files["faro-wordmark-color.svg"] = svg(width + margin * 2, 204, "Faro wordmark", "  " + mark)

    # 横版：符号的环比 f 的字身略高（直径 160 对 154），far 离环的右边缘 44
    mark, width = wordmark(232, 202)
    files["faro-horizontal-color.svg"] = svg(232 + width + 36, 256, "Faro logo", f"  {lamp(108, 146, 80, group='symbol')}\n  {mark}")

    # 竖版：符号在上，字标在下居中，上下留 28，中间隔 36
    top, gap, sr = 28, 36, 96
    _, width = wordmark(0, 0)
    mark, _ = wordmark(28, top + reach(sr) + sr + gap + 153.6)
    files["faro-stacked-color.svg"] = svg(width + 56, top + reach(sr) + sr + gap + 156.2 + 28, "Faro logo, stacked",
                                          f"  {lamp((width + 56) / 2, top + reach(sr), sr, group='symbol')}\n  {mark}")

    for name, text in files.items():
        with open(os.path.join(kit, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {name}  {len(text)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

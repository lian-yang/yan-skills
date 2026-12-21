#!/usr/bin/env python3
"""examples/faro/sheet.py —— 把 kit/ 里的主稿排成一页 PNG：浅底、深底、小尺寸、App 图标。

交付前先用眼睛过一遍：量测脚本说没问题是下限，这一页是用来看比例、对齐和“读成什么”的。

Usage:
  python3 sheet.py          # 写出 kit.png（1200×720）
"""
import base64
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "kit")
RENDER = os.path.expanduser("~/.agents/skills/logo-design/scripts/render_png.py")
LIGHT, DARK, PLATE = "#F4F6F8", "#1D1D1F", "#E4E8EC"


def inner(name):
    """去掉外层 <svg>，留里面的一切；嵌进大图时由外面给位置和大小。"""
    with open(os.path.join(KIT, name), encoding="utf-8") as fh:
        text = fh.read()
    vb = re.search(r'viewBox="([^"]+)"', text).group(1).split()
    body = re.sub(r'^.*?<svg[^>]*>', "", text, count=1, flags=re.S).rsplit("</svg>", 1)[0]
    return body, float(vb[2]), float(vb[3])


def place(x, y, name, w=None, h=None):
    body, vw, vh = inner(name)
    w = w or h * vw / vh
    h = h or w * vh / vw
    return f'<svg x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" viewBox="0 0 {vw:g} {vh:g}">{body}</svg>', w, h


def tile(x, y, png, size):
    with open(png, "rb") as fh:
        data = base64.b64encode(fh.read()).decode()
    return f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:image/png;base64,{data}"/>'


def main():
    parts = [f'<rect width="1200" height="720" fill="{LIGHT}"/>', f'<rect x="600" width="600" height="720" fill="{DARK}"/>']
    # 第一行：横版，浅底用彩色、深底用反白
    parts.append(place(48, 56, "faro-horizontal-color.svg", w=480)[0])
    parts.append(place(648, 56, "faro-horizontal-white.svg", w=480)[0])
    # 第二行：竖版、字标，下面一排小件：单色符号、Android 启动图标、圆形图标 / 反白符号、Apple Touch 图标、遮罩预览
    parts.append(place(48, 268, "faro-stacked-color.svg", h=240)[0])
    parts.append(place(648, 268, "faro-stacked-white.svg", h=240)[0])
    parts.append(place(330, 290, "faro-wordmark-color.svg", w=240)[0])
    parts.append(place(930, 290, "faro-wordmark-white.svg", w=240)[0])
    app = os.path.join(KIT, "app-icon")
    parts.append(place(330, 440, "faro-symbol-mono-0f7c80.svg", w=80)[0])
    parts.append(tile(420, 440, os.path.join(app, "android/res/mipmap-xxxhdpi/ic_launcher.png"), 80))
    parts.append(tile(510, 440, os.path.join(app, "android/res/mipmap-xxxhdpi/ic_launcher_round.png"), 80))
    parts.append(place(930, 440, "faro-symbol-white.svg", w=80)[0])
    parts.append(tile(1020, 440, os.path.join(app, "web/apple-touch-icon.png"), 80))
    parts.append(tile(1110, 440, os.path.join(app, "previews/mask-circle-192.png"), 80))
    # 第三行：小尺寸梯子，底边对齐。符号 64 / 32 / 16，横版高 40 / 28，真实的 16 px favicon；Android 低密度图标按原尺寸放
    base = 624
    x = 48
    for size in (64, 32, 16):
        parts.append(place(x, base - size, "faro-symbol-color.svg", w=size)[0])
        x += size + 24
    x += 24
    for h in (40, 28):
        w = 613 / 256 * h
        parts.append(place(x, base - h, "faro-horizontal-color.svg", w=w)[0])
        x += w + 24
    parts.append(tile(x + 8, base - 16, os.path.join(KIT, "favicon-16.png"), 16))
    x = 648
    for size in (64, 32, 16):
        parts.append(place(x, base - size, "faro-symbol-white.svg", w=size)[0])
        x += size + 24
    parts.append(tile(790, base - 72, os.path.join(app, "android/res/mipmap-hdpi/ic_launcher.png"), 72))
    parts.append(tile(1040, 548, os.path.join(app, "web/icon-512.png"), 128))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 720" width="1200" height="720">'
           f'{"".join(parts)}</svg>')
    out = os.path.join(HERE, "kit.png")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "sheet.svg")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(svg)
        subprocess.run([sys.executable, RENDER, src, "--width", "1200", "--height", "720", "-o", out], check=True,
                       capture_output=True)
    print(f"wrote kit.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())

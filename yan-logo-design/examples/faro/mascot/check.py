#!/usr/bin/env python3
"""examples/faro/mascot/check.py —— 六张吉祥物出了以后的事实核对和拼图。

ip-as-logo 说一批是一次抽签，六张全部交、不排名。这个脚本只做两件事：把每张图量出来的事实列成表（尺寸、字节、
三个角的底色、主体占了画布多大、前几种颜色各占多少），再把六张拼成一页和一排 120 px 的小图。它不打分、不筛。

Usage:
  python3 check.py <输出目录> <六张或几张 PNG，按 A1 A2 B1 B2 C1 C2 的顺序>
写出 <输出目录>/sheet.png（每张 384 px）和 <输出目录>/thumbs.png（每张 120 px）。
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
import pngio  # noqa: E402

STEPS = 8          # 采样步长：每 8 个像素取 1 个
BIN = 24           # 颜色量化到 24 一档，抗锯齿和小渐变归到同一档
TOLERANCE = 60     # 和左上角底色的平方差超过它，算主体


def close(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) <= TOLERANCE ** 2


def facts(path):
    image = pngio.read(path)
    w, h = image.width, image.height
    corners = [image.pixel(2, 2), image.pixel(w - 3, 2), image.pixel(2, h - 3), image.pixel(w - 3, h - 3)]
    bg = corners[0]
    x0, y0, x1, y1 = w, h, -1, -1
    bins = {}
    for y in range(0, h, STEPS):
        for x in range(0, w, STEPS):
            p = image.pixel(x, y)
            if p[3] < 250 or not close(p, bg):
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
            key = tuple((p[i] // BIN) * BIN + BIN // 2 for i in range(3))
            bins[key] = bins.get(key, 0) + 1
    total = sum(bins.values())
    top = sorted(bins.items(), key=lambda kv: -kv[1])[:4]
    box = None if x1 < 0 else (x0, y0, x1 + 1, y1 + 1)
    return {
        "file": os.path.basename(path), "size": f"{w}×{h}", "bytes": os.path.getsize(path),
        "corners": " ".join("%02X%02X%02X" % c[:3] for c in corners), "corners_same": all(close(c, bg) and close(corners[0], c) for c in corners[:2] + corners[3:]),   # 左下角归角色，看其余三角
        "alpha": image.transparent_pixels() > 0,
        "box": box, "fill": None if not box else ((box[2] - box[0]) / w, (box[3] - box[1]) / h,
                                                   box[0] <= 1, h - box[3] <= 2 * STEPS),   # 左边缘、底边到没到
        "top": [("%02X%02X%02X" % k, n / total) for k, n in top],
    }


def montage(paths, out, cell, tile):
    subprocess.run(["magick", "montage", "-quiet", *paths, "-tile", tile, "-geometry", f"{cell}x{cell}+{cell // 16}+{cell // 16}",
                    "-background", "#1D1D1F", out], check=True)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    out, paths = argv[1], argv[2:]
    os.makedirs(out, exist_ok=True)
    for path in paths:
        f = facts(path)
        fill = "没有主体" if not f["fill"] else "宽 %d%%、高 %d%%，左边缘%s、底边%s" % (
            round(f["fill"][0] * 100), round(f["fill"][1] * 100), "到了" if f["fill"][2] else "没到", "到底" if f["fill"][3] else "没到底")
        print(f"{f['file']:16s} {f['size']:11s} {f['bytes']:>9,d} 字节  除左下角外三角{'一致' if f['corners_same'] else '不一致'}（左上 右上 左下 右下 {f['corners']}）"
              f"{'  带透明' if f['alpha'] else ''}  主体{fill}")
        print(" " * 17 + "颜色占比 " + "  ".join(f"{c} {n:.0%}" for c, n in f["top"]))
    montage(paths, os.path.join(out, "sheet.png"), 384, "3x2")
    montage(paths, os.path.join(out, "thumbs.png"), 120, "6x1")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

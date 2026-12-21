#!/usr/bin/env python3
"""measure.py —— 把 logo 渲染成真实的小尺寸，从像素上量它还剩什么。

svg_audit.py 查的是源文件：有没有活文字、颜色几种、锚点几个、角度歪不歪。它查不了一件更要紧的事：
这个图形缩到 32 px、16 px 以后还剩什么。这里把每个文件渲染成几个真实尺寸，按 alpha 把墨迹抠出来，
数它有几块、有几个洞，再和 128 px 的参照图比：
  少了一块   这个零件缩小以后没了，或者和邻居粘在了一起
  多了一块   一根细线断成了两截
  少了一个洞 字碗、缺口、负空间缩小以后糊死了
另外量最小的零件和最窄的洞各有几个像素：2 px 以下的线和缝，在屏幕上就是没有。

SVG 交给 logo-design 技能的 render_png.py 渲染（本机走 Chrome 后端），PNG 直接量。

Usage:
  python3 measure.py symbol.svg                       # 印出来给人看
  python3 measure.py favicon.svg --min 16             # 这个文件声明最小用到 16 px
  python3 measure.py app-icon.png --tile              # 带底色的方图：量图标主体占底板的比例，圆形裁切切不切得到
  python3 measure.py fg-432.png --safe 0.611          # 墨迹跑出中间 66/108 安全区多少
  python3 measure.py a.svg b.svg c.svg --json

默认声明最小尺寸 32 px，浏览器标签页和 App 列表里的常见尺寸；低于它的尺寸只报不断。
--tile 把四角的平均色当底色（四角彼此相差不超过 8 级，生成的图底色常带一点噪点），和它差得多的像素算墨迹；
四角差得更多（照片、明显的渐变）就不按底板量。
--safe 是安全区的直径占画布边长的比例，Android 自适应图标是 66/108 ≈ 0.611。

退出码：1 有没通过项（不小于声明最小尺寸的渲染里丢了块或洞，或者墨迹顶着画布边、出了安全区）；0 其余情况。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pngio  # noqa: E402

DEFAULT_RENDERER = "~/.agents/skills/logo-design/scripts/render_png.py"
INK = 128  # alpha 到了这个数算墨迹
UNEVEN = "四角不是同一种不透明的颜色（差超过 8 级，或者带透明），不按底板量；主体占多大、圆形裁切这两项这次没有。"
TILE_TOLERANCE = 60  # --tile 时，和底色的 RGB 差加起来超过它算墨迹
CORNER_SPREAD = 8   # --tile 时，四角每个通道相差不超过它算同一种底色；生成的图底色常带一点噪点
SPECK = 0.0001      # --tile 时，面积不到画布万分之一的碎屑、针孔不算零件和洞；照片、渐变一类的底色超过 30 块就不数了
Part = namedtuple("Part", "area x0 y0 x1 y1 cx cy")
VIEWBOX = re.compile(r'viewBox="\s*([-\d.]+)[ ,]+([-\d.]+)[ ,]+([-\d.]+)[ ,]+([-\d.]+)')
OK, INFO, WARN, FAIL = "OK", "INFO", "WARN", "FAIL"


def label(mask, width, height):
    """mask 里值为 1 的像素，四邻接连通的归成一块。"""
    seen = bytearray(width * height)
    parts = []
    for start in range(width * height):
        if not mask[start] or seen[start]:
            continue
        seen[start] = 1
        stack, area, sx, sy = [start], 0, 0, 0
        x0, y0, x1, y1 = width, height, -1, -1
        while stack:
            p = stack.pop()
            x, y = p % width, p // width
            area += 1
            sx += x
            sy += y
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
            if x and mask[p - 1] and not seen[p - 1]:
                seen[p - 1] = 1
                stack.append(p - 1)
            if x < width - 1 and mask[p + 1] and not seen[p + 1]:
                seen[p + 1] = 1
                stack.append(p + 1)
            if y and mask[p - width] and not seen[p - width]:
                seen[p - width] = 1
                stack.append(p - width)
            if y < height - 1 and mask[p + width] and not seen[p + width]:
                seen[p + width] = 1
                stack.append(p + width)
        parts.append(Part(area, x0, y0, x1 + 1, y1 + 1, sx / area, sy / area))
    return parts


def measure_mask(mask, width, height, min_area=0):
    """一块 0/1 的 mask：墨迹的外框、四边留白、块和洞、最小的块和最窄的洞。
    min_area 大于 0 时（带底板的生成图），面积不到它的碎屑不算零件、针孔不算洞，只计数报出来。"""
    enclosed = [p for p in label(bytearray(1 - v for v in mask), width, height)
                if p.x0 > 0 and p.y0 > 0 and p.x1 < width and p.y1 < height]
    holes = [p for p in enclosed if p.area >= min_area]
    pinholes = len(enclosed) - len(holes)
    everything = label(mask, width, height)
    parts = [p for p in everything if p.area >= min_area]
    specks = len(everything) - len(parts)
    out = {"width": width, "height": height, "parts": len(parts), "holes": len(holes), "specks": specks, "pinholes": pinholes,
           "smallest_part": min((min(p.x1 - p.x0, p.y1 - p.y0) for p in parts), default=0),
           "smallest_hole": min((min(p.x1 - p.x0, p.y1 - p.y0) for p in holes), default=0),
           "hole_parts": holes, "ink_parts": parts}
    if parts:
        x0, y0 = min(p.x0 for p in parts), min(p.y0 for p in parts)
        x1, y1 = max(p.x1 for p in parts), max(p.y1 for p in parts)
        out["bbox"] = [x0, y0, x1, y1]
        out["margins"] = {"left": x0, "right": width - x1, "top": y0, "bottom": height - y1}
        out["ink"] = sum(p.area for p in parts)
    else:
        out["bbox"], out["margins"], out["ink"] = None, None, 0
    return out


def ink_mask(image, ink=INK):
    return bytearray(1 if a >= ink else 0 for a in image.data[3::4])


def mask_of(path, tile=False):
    """读一张 PNG，返回它的墨迹量测。"""
    image = pngio.read(path)
    mask, bg = tile_mask(image) if tile else (ink_mask(image), None)
    return measure_mask(mask, image.width, image.height, speck_area(image.width, image.height) if bg else 0)


def speck_area(width, height):
    return max(1, round(width * height * SPECK))


def tile_mask(image, tolerance=TILE_TOLERANCE, spread=CORNER_SPREAD):
    """带底板的图：返回 (mask, 底色)。底色取四角的平均；四角不透明、彼此每个通道相差不超过 spread 才算同一种底色，
    否则（照片、明显的渐变、带透明）底色为 None，mask 为空。"""
    w, h, d = image.width, image.height, image.data
    corners = [image.pixel(0, 0), image.pixel(w - 1, 0), image.pixel(0, h - 1), image.pixel(w - 1, h - 1)]
    if any(c[3] != 255 for c in corners) or any(max(c[i] for c in corners) - min(c[i] for c in corners) > spread for i in range(3)):
        return bytearray(w * h), None
    br, bg, bb = (round(sum(c[i] for c in corners) / 4) for i in range(3))
    red, green, blue = d[0::4], d[1::4], d[2::4]
    return bytearray(1 if abs(red[i] - br) + abs(green[i] - bg) + abs(blue[i] - bb) > tolerance else 0
                     for i in range(w * h)), (br, bg, bb, 255)


def outside_circle(mask, width, height, diameter_ratio):
    """跑出中间那个圆的墨迹占全部墨迹的比例。圆的直径 = diameter_ratio × 短边，圆心在画布中心。"""
    r = min(width, height) * diameter_ratio / 2
    cx, cy = (width - 1) / 2, (height - 1) / 2
    inside = total = 0
    for y in range(height):
        for x in range(width):
            if mask[y * width + x]:
                total += 1
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    inside += 1
    return 1 - inside / total if total else 0.0


def describe(p):
    return f"({p.cx:.0f},{p.cy:.0f}) 附近 {p.x1 - p.x0}×{p.y1 - p.y0} 的那一块"


def compare(ref, small, size, min_size):
    """拿一个小尺寸和参照图比，返回 [(级别, 代号, 说明)]。"""
    level = FAIL if size >= min_size else INFO
    out = []
    scale = ref["width"] / small["width"]
    taken = set()
    for s in small["ink_parts"]:
        best, best_d = None, 1e9
        for i, r in enumerate(ref["ink_parts"]):
            d = ((r.cx / scale - s.cx) ** 2 + (r.cy / scale - s.cy) ** 2) ** 0.5
            if d < best_d:
                best, best_d = i, d
        reach = max(2.0, (ref["ink_parts"][best].x1 - ref["ink_parts"][best].x0) * scale / 2) if ref["ink_parts"] else 0
        if best is not None and best_d <= reach and best not in taken:
            taken.add(best)
    lost = [r for i, r in enumerate(ref["ink_parts"]) if i not in taken]
    split = len(small["ink_parts"]) - len(taken)
    prefix = "" if size >= min_size else f"低于声明的最小尺寸 {min_size} px，只报不断。"
    if lost:
        out.append((level, "parts-lost", f"{size} px：少了 {len(lost)} 块，" + "；".join("参照图里 " + describe(r) for r in lost[:3]) + "没了或和邻居粘上了。" + prefix))
    if split > 0:
        out.append((level, "parts-split", f"{size} px：多出 {split} 块，有细线断成了几截。" + prefix))
    if small["holes"] < ref["holes"]:
        out.append((level, "holes-lost", f"{size} px：少了 {ref['holes'] - small['holes']} 个洞，字碗、缺口或负空间糊死了。" + prefix))
    elif small["holes"] > ref["holes"]:
        out.append((WARN if size >= min_size else INFO, "holes-new", f"{size} px：多出 {small['holes'] - ref['holes']} 个洞。"))
    if size >= min_size and (small["smallest_part"] < 2 or (small["holes"] and small["smallest_hole"] < 2)):
        hole = f"，最窄的洞 {small['smallest_hole']} px" if small["holes"] else ""
        out.append((WARN, "thin", f"{size} px：最小的零件 {small['smallest_part']} px{hole}；2 px 以下的线和缝在屏幕上留不住。"))
    return out


def view_box(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4096)
    except OSError:
        return None
    m = VIEWBOX.search(head)
    return [float(v) for v in m.groups()] if m else None


def render(svg, size, out, renderer):
    """调 logo-design 的 render_png.py；不是方图的按宽高比给出画框，保证短边正好是 size。"""
    vb = view_box(svg)
    cmd = [sys.executable, renderer]
    if vb and vb[2] != vb[3] and vb[3]:
        ratio = vb[2] / vb[3]
        cmd += ["--width", str(max(1, round(size * ratio))), "--height", str(size)] if ratio >= 1 else \
               ["--width", str(size), "--height", str(max(1, round(size / ratio)))]
    else:
        cmd += ["--size", str(size)]
    proc = subprocess.run(cmd + [svg, "-o", out], capture_output=True, text=True)
    if proc.returncode or not os.path.exists(out):
        raise RuntimeError(f"渲染 {os.path.basename(svg)} 到 {size} px 失败：{(proc.stderr or proc.stdout).strip()[-300:]}")
    return out


def measure_file(path, sizes, ref_size, min_size, renderer, workdir, tile=False, safe=None):
    findings = []
    is_png = path.lower().endswith(".png")
    if is_png:
        image = pngio.read(path)
        mask, bg = tile_mask(image) if tile else (ink_mask(image), None)
        ref = measure_mask(mask, image.width, image.height, speck_area(image.width, image.height) if bg else 0)
        smalls = []
    else:
        renderer = os.path.expanduser(renderer)
        if not os.path.exists(renderer):
            raise RuntimeError(f"找不到渲染脚本 {renderer}；它随 logo-design 技能安装：npx skills add kaankiziltug/logo-design-skill --skill logo-design -g -y")
        jobs = {ref_size: os.path.join(workdir, f"{os.path.basename(path)}-{ref_size}.png")}
        jobs.update({s: os.path.join(workdir, f"{os.path.basename(path)}-{s}.png") for s in sizes})
        with ThreadPoolExecutor(max_workers=min(4, len(jobs))) as pool:
            list(pool.map(lambda kv: render(path, kv[0], kv[1], renderer), jobs.items()))
        reference = pngio.read(jobs[ref_size])
        mask, bg = tile_mask(reference) if tile else (ink_mask(reference), None)
        ref = measure_mask(mask, reference.width, reference.height, speck_area(reference.width, reference.height) if bg else 0)
        smalls = [(s, mask_of(jobs[s], tile)) for s in sizes]
    w, h = ref["width"], ref["height"]
    if ref["bbox"] is None:
        if tile and bg is None:
            findings.append((INFO, "tile-uneven", UNEVEN))   # 四角不是一种颜色（比如角色占着左下角），不是图空了
        else:
            findings.append((FAIL, "empty", "这张图里没有墨迹。"))
        return {"file": path, "min": min_size, "canvas": [w, h], "reference": ref, "sizes": [], "findings": findings}
    m = ref["margins"]
    if min(m.values()) <= 0:
        findings.append((FAIL, "touches-edge", f"墨迹顶着画布边（留白 左{m['left']} 右{m['right']} 上{m['top']} 下{m['bottom']}），已经裁掉或没有留净空。"))
    if m["top"] - m["bottom"] > max(w, h) * 0.03:
        findings.append((INFO, "sits-low", f"上留白 {m['top']}、下留白 {m['bottom']}，整体偏低；视觉中心略高于几何中心，往上挪一点。"))
    if tile and bg is not None:   # 四角不匀的已经在上面报过 tile-uneven 并返回
        if ref["parts"] > 30:
            findings.append((INFO, "tile-textured", f"去掉碎屑以后还有 {ref['parts']} 块：底色不是纯色（渐变、噪点或照片），块和洞的数说明不了什么，只看主体占多大。"))
        else:
            bw, bh = ref["bbox"][2] - ref["bbox"][0], ref["bbox"][3] - ref["bbox"][1]
            coverage = outside_circle(mask, w, h, 1.0)
            info = f"底色 #{bg[0]:02X}{bg[1]:02X}{bg[2]:02X}，主体占画布宽 {bw / w:.0%}、高 {bh / h:.0%}"
            if not (0.55 <= bw / w <= 0.70 and 0.55 <= bh / h <= 0.70):   # 和提示里写的范围一致；appicons.py 默认放在 64%
                findings.append((WARN, "symbol-size", info + "；图标主体一般占 55–70%，太小显得空，太大在遮罩里发挤。"))
            else:
                findings.append((OK, "symbol-size", info + "。"))
            if coverage > 0:
                findings.append((WARN, "circle-crop", f"圆形裁切会切掉 {coverage:.1%} 的主体；头像位和圆形遮罩里会缺角。"))
    if safe is not None:
        ratio = outside_circle(mask, w, h, safe)
        if ratio > 0.01:
            findings.append((FAIL, "outside-safe", f"{ratio:.1%} 的墨迹在安全区（直径 {safe:.0%}）以外，各种形状的遮罩会切掉它。"))
        elif ratio > 0:
            findings.append((WARN, "outside-safe", f"{ratio:.2%} 的墨迹压在安全区边上。"))
    rows = [{"size": s, **{k: v for k, v in r.items() if k not in ("ink_parts", "hole_parts")}} for s, r in smalls]
    for s, r in smalls:
        findings += compare(ref, r, s, min_size)
    return {"file": path, "min": min_size, "canvas": [w, h], "tile": bg, "tile_mode": tile, "safe": safe,
            "reference": {k: v for k, v in ref.items() if k not in ("ink_parts", "hole_parts")},
            "sizes": rows, "findings": findings}


def print_report(result):
    ref = result["reference"]
    print(f"\n=== {os.path.basename(result['file'])}  参照 {result['canvas'][0]}×{result['canvas'][1]}  声明最小 {result['min']} px")

    def row(label, r):
        m = r.get("margins") or {"left": 0, "right": 0, "top": 0, "bottom": 0}
        skipped = [f"{r[k]} {word}" for k, word in (("specks", "处碎屑"), ("pinholes", "个针孔")) if r.get(k)]
        return (f"  {label:>5}  {r['width']}×{r['height']:<4} 块 {r['parts']}  洞 {r['holes']}   最小零件 {r['smallest_part']} px"
                f"   最窄的洞 {r['smallest_hole']} px   留白 左{m['left']} 右{m['right']} 上{m['top']} 下{m['bottom']}"
                + (f"   没算 {'、'.join(skipped)}" if skipped else ""))

    if ref:
        print(row("参照", ref))
    for r in result["sizes"]:
        print(row(f"{r['size']} px", r) + ("" if r["size"] >= result["min"] else "   低于最小尺寸，只报不断"))
    icon = {"FAIL": "✖", "WARN": "▲", "INFO": "·", "OK": "✔"}
    for level, code, msg in sorted(result["findings"], key=lambda f: [FAIL, WARN, INFO, OK].index(f[0])):
        print(f"  {icon[level]} {level:4s} [{code}] {msg}")
    if not any(f[0] in (FAIL, WARN) for f in result["findings"]):
        print("  ✔ 没有没通过项")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--min", type=int, default=32, help="这个文件声明最小用到的像素尺寸，默认 32")
    ap.add_argument("--sizes", type=int, nargs="+", default=[16, 32, 48], help="要试的小尺寸")
    ap.add_argument("--ref", type=int, default=128, dest="ref_size", help="参照图的短边，默认 128")
    ap.add_argument("--renderer", default=os.environ.get("LOGO_RENDER", DEFAULT_RENDERER), help="render_png.py 的位置")
    ap.add_argument("--tile", action="store_true", help="按带底板的方图量：主体占底板的比例、圆形裁切")
    ap.add_argument("--safe", type=float, help="安全区直径占画布边长的比例，例如 0.611")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--keep", help="把渲染出来的各尺寸 PNG 留在这个目录")
    a = ap.parse_args(argv)
    workdir = a.keep or tempfile.mkdtemp(prefix="yan-logo-measure-")
    os.makedirs(workdir, exist_ok=True)
    results, rc = [], 0
    for path in a.files:
        try:
            r = measure_file(path, sorted(set(a.sizes)), a.ref_size, a.min, a.renderer, workdir, a.tile, a.safe)
        except Exception as exc:
            rc = 1
            r = {"file": path, "error": str(exc), "findings": [(FAIL, "error", str(exc))], "sizes": [], "reference": None, "canvas": [0, 0], "min": a.min}
        results.append(r)
        rc = rc or any(f[0] == FAIL for f in r["findings"])
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print_report(r)
        print(f"\n{len(results)} 个文件，结果：{'有没通过项' if rc else '没有没通过项'}")
    return rc


if __name__ == "__main__":
    sys.exit(main())

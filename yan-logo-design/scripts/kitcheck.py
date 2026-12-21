#!/usr/bin/env python3
"""kitcheck.py —— 交出去之前，核对一整套 logo 文件是不是一套：同一张图只换了色、单色版真的只有一种颜色、变体齐全、尺寸对得上。

设计稿能不能用，看的是一个图形；交付包能不能用，看的是一整套文件之间的一致性。svg_audit.py 一个文件一个文件地查，
查不到文件之间的事：有人把白色版重画了一遍、单色版里混进了第二种颜色、缺了深色底上用的那一版、名叫 512 的图其实是 500。
这里补的就是这些。单个文件的结构检查仍然调上游的 svg_audit.py，把它的 FAIL 和 WARN 项原样带过来（规则名前加 upstream:），
这里只补它没有的几条：没烘焙的 clipPath、<image> 以外的外部引用、内嵌字体。两边口径不一样的地方，听上游的。

Usage:
  python3 kitcheck.py <目录>                                # 目录里所有 SVG、PNG、ICO
  python3 kitcheck.py dist/ --require faro-symbol faro-horizontal   # 这几族必须有 color / black / white
  python3 kitcheck.py dist/ --json

文件名约定和 export_variants.py 加 --name 的一致：<族名>-color.svg 是主稿，<族名>-black|white|inverse|mono-<hex>.svg 是换色版。
同一族里各个换色版的路径、基本图形和 viewBox 必须一模一样，只许颜色不同。<族名>-square|favicon|app-icon.svg 是派生稿
（加了留白或底板），不参与这项比较。带数字的 PNG 像素尺寸要和数字一致；favicon.ico 里要有 16/32/48；
apple-touch-icon.png 是 180；iOS 的 icon-60@2x.png 是 120。
目录里要有一份使用说明（LOGO.md、README、guide 之类的 md、html 或 pdf）：净空、最小尺寸、允许的变体和误用清单得和文件放在一起。

退出码：1 有没通过项；0 其余情况。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pngio  # noqa: E402

COLOR_VARIANTS = "color|black|white|inverse|gray|grey"
VARIANT = re.compile(rf"^(?P<family>.+?)-(?P<variant>{COLOR_VARIANTS}|mono-(?P<hex>[0-9A-Fa-f]{{6}}))\.svg$")
SIZED_PNG = re.compile(r"^(?:.*-)?(?P<n>\d+)(?:x(?P=n))?\.png$")
IOS_PNG = re.compile(r"^icon-(?P<pt>\d+(?:\.\d+)?)@(?P<scale>\d)x\.png$")
NAMED_PNG = {"apple-touch-icon.png": 180, "favicon-16.png": 16, "favicon-32.png": 32, "favicon-48.png": 48,
             "icon-192.png": 192, "icon-512.png": 512, "icon-1024.png": 1024}
GUIDE = re.compile(r"(logo|readme|guide|guideline|usage|brand)", re.I)
GEOMETRY = {"rect": ("x", "y", "width", "height", "rx", "ry"), "circle": ("cx", "cy", "r"), "ellipse": ("cx", "cy", "rx", "ry"),
            "line": ("x1", "y1", "x2", "y2"), "polygon": ("points",), "polyline": ("points",)}
SHAPES = set(GEOMETRY) | {"path"}
AUDIT = "~/.agents/skills/logo-design/scripts/svg_audit.py"
NAMED = {"black": "#000000", "white": "#FFFFFF"}
OK, INFO, WARN, FAIL = "OK", "INFO", "WARN", "FAIL"
ORDER = [FAIL, WARN, INFO, OK]


def tag(el):
    return el.tag.rsplit("}", 1)[-1]


def hexcolor(raw):
    """颜色统一成小写的 #rrggbb；认不出的原样保留，none 归一成 none。"""
    v = (raw or "").strip()
    key = v.lower()
    if key in NAMED:
        return NAMED[key].lower()
    if re.fullmatch(r"#[0-9A-Fa-f]{3}", v):
        return "#" + "".join(c * 2 for c in v[1:]).lower()
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
        return v.lower()
    return key


def read_svg(path):
    """返回 (根元素, 文本)。解析不了时抛 ET.ParseError。"""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    start = text.find("<svg")
    return ET.fromstring(text[start:] if start >= 0 else text), text


def signature(root):
    """一个文件里全部图形的指纹：viewBox、每个路径的 d、每个基本图形的坐标、每个变换。颜色不在里面。"""
    items = [f"viewBox={root.get('viewBox')}"]
    for el in root.iter():
        name = tag(el)
        if name == "path":
            items.append("path " + re.sub(r"\s+", " ", el.get("d", "")).strip())
        elif name in GEOMETRY:
            items.append(name + " " + " ".join(f"{k}={el.get(k)}" for k in GEOMETRY[name]))
        if el.get("transform"):
            items.append(f"{name} transform={el.get('transform')}")
    return sorted(items)


def paints(root):
    """文件里用到的所有颜色（fill 和 stroke，沿着 <g> 继承）。"""
    colors, stack = set(), [(root, "#000000", "none")]
    while stack:
        el, fill, stroke = stack.pop()
        name = tag(el)
        fill, stroke = el.get("fill", fill), el.get("stroke", stroke)
        if name in SHAPES:
            for value in (fill, stroke):
                value = hexcolor(value)
                if value not in ("", "none"):
                    colors.add(value)
        stack.extend((child, fill, stroke) for child in el)
    return colors


def check_svg(path, out):
    """单个文件里上游没查的那几条。返回 (根元素, 颜色集合) 或 None。"""
    name = os.path.basename(path)
    try:
        root, text = read_svg(path)
    except ET.ParseError as exc:
        out.append((FAIL, "svg-parse", f"{name} 不是合法的 XML：{exc}"))
        return None
    for el in root.iter():
        if tag(el) == "image":
            continue   # <image> 连同它引的外部文件，都归上游的 raster-image 管
        ref = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""
        if ref and not ref.startswith("#") and not ref.startswith("data:"):
            out.append((FAIL, "external-ref", f"{name} 引用了外部文件 {ref[:60]}，换一个地方打开就丢了。"))
            break
    if "font-face" in text or "<font" in text:
        out.append((FAIL, "font-dependency", f"{name} 内嵌了字体；终稿里的字要转成轮廓路径。"))
    if any(tag(el) == "clipPath" for el in root.iter()):
        out.append((WARN, "unbaked", f"{name} 里有 clipPath；切开、刺绣和一部分工具处理不了，交付稿要把它烤进路径。"))
    return root, paints(root)


def expected_pixels(name):
    """按文件名推这张 PNG 该有多大；推不出返回 None。"""
    if name in NAMED_PNG:
        return NAMED_PNG[name]
    m = IOS_PNG.match(name)
    if m:
        return int(round(float(m.group("pt")) * int(m.group("scale"))))
    m = SIZED_PNG.match(name)
    return int(m.group("n")) if m else None


def check_rasters(root_dir, out):
    files = [os.path.join(base, f) for base, _, names in os.walk(root_dir) for f in names]
    checked = 0
    for path in sorted(files):
        name, rel = os.path.basename(path), os.path.relpath(path, root_dir)
        if name.lower().endswith(".ico"):
            sizes = set()
            with open(path, "rb") as fh:
                head = fh.read(6)
                count = head[4] | head[5] << 8 if len(head) == 6 else 0
                for _ in range(count):
                    entry = fh.read(16)
                    if entry:
                        sizes.add(entry[0] or 256)
            good = sizes >= {16, 32, 48}
            out.append((OK if good else FAIL, "ico", f"{rel} 里有 {sorted(sizes)} 这几档" + ("。" if good else "，缺 16/32/48。")))
            checked += 1
            continue
        if not name.lower().endswith(".png"):
            continue
        want = expected_pixels(name)
        try:
            w, h, _, _ = pngio.header(path)
        except ValueError as exc:
            out.append((FAIL, "png-read", f"{rel} 读不了：{exc}"))
            continue
        if want and max(w, h) != want:   # 一个数说的是长边：横版、竖版的 1200 不是 1200×1200
            out.append((FAIL, "png-size", f"{rel} 是 {w}×{h}，文件名说的是长边 {want}。"))
        elif want:
            out.append((OK, "png-size", f"{rel} 是 {w}×{h}，和文件名一致。"))
        if name in ("play-store-512.png", "icon-1024.png") and pngio.read(path).transparent_pixels():
            out.append((FAIL, "store-alpha", f"{rel} 带透明像素；商店图标必须不带透明通道。"))
        if name == "play-store-512.png" and os.path.getsize(path) > 1024 * 1024:
            out.append((FAIL, "play-store-size", f"{rel} 超过 1024 KB。"))
        checked += 1
    return checked


def check_family(family, members, out):
    """同一族的各个换色版：图形要一样，单色版要真的只有一种颜色。"""
    sigs = {v: signature(root) for v, (root, _) in members.items()}
    base = next(iter(sigs.values()))
    odd = [v for v, sig in sigs.items() if sig != base]
    if odd:
        other = next(v for v in sigs if v not in odd)
        out.append((FAIL, "redrawn", f"{family}-{'、'.join(odd)}.svg 和 {family}-{other}.svg 的图形不一样：换色版只能是同一张图换色，不能重画。"))
    else:
        out.append((OK, "same-drawing", f"{family}：{' / '.join(sorted(members))} 是同一张图换色。"))
    for v, (_, colors) in members.items():
        want = {"black": "#000000", "white": "#ffffff"}.get(v) or ("#" + v[5:].lower() if v.startswith("mono-") else None)
        if want and colors - {want, "currentcolor"}:
            out.append((FAIL, "not-one-colour", f"{family}-{v}.svg 里还有别的颜色 {sorted(colors - {want, 'currentcolor'})}；单色版只能有 {want}。"))
    if "color" in members and len(members["color"][1]) > 3:
        out.append((WARN, "many-colours", f"{family}-color.svg 用了 {len(members['color'][1])} 种颜色；没有概念上的理由，不要超过三种。"))


def upstream(svgs, out):
    """调 logo-design 的 svg_audit.py，把它的 FAIL 和 WARN 项原样带过来，规则名前加 upstream:。没装就说明一句。"""
    audit = os.path.expanduser(AUDIT)
    if not svgs:
        return
    if not os.path.exists(audit):
        out.append((INFO, "no-upstream", "没装 logo-design 技能，单个文件的结构检查（活文字、位图、角度、对比度）这次没有跑。"))
        return
    proc = subprocess.run([sys.executable, audit, "--json", *svgs], capture_output=True, text=True)
    try:
        results = json.loads(proc.stdout)
    except ValueError:
        out.append((WARN, "upstream-failed", f"svg_audit.py 没有给出结果：{(proc.stderr or proc.stdout).strip()[-200:]}"))
        return
    groups = {}
    for r in results:
        if "error" in r:
            out.append((FAIL, "upstream:parse", f"{r['file']}：{r['error']}"))
        for f in r.get("findings", []):
            if f["level"] in (FAIL, WARN):
                groups.setdefault((f["level"], "upstream:" + f["code"], f["message"]), []).append(r["file"])
    for (level, code, message), files in sorted(groups.items(), key=lambda g: (ORDER.index(g[0][0]), g[0][2])):
        files = sorted(files)
        where = files[0] if len(files) == 1 else f"{files[0]} 等 {len(files)} 个文件"   # 换色版是同一张图，同一句话只说一遍
        out.append((level, code, f"{where}：{message}"))


def run(root_dir, require):
    root_dir = os.path.abspath(root_dir)
    out, svgs, families = [], {}, {}
    for base, _, names in os.walk(root_dir):
        for name in sorted(names):
            if name.lower().endswith(".svg"):
                svgs[name] = os.path.join(base, name)
                m = VARIANT.match(name)
                if m:
                    families.setdefault(m.group("family"), {})[m.group("variant")] = os.path.join(base, name)
    parsed = {}
    for name, path in svgs.items():
        result = check_svg(path, out)
        if result:
            parsed[name] = result
    upstream(list(svgs.values()), out)
    for family, members in sorted(families.items()):
        whole = {v: parsed[os.path.basename(p)] for v, p in members.items() if os.path.basename(p) in parsed}
        if len(whole) == len(members):   # 有文件解析不了时，它的 FAIL 已经报过了，不拿来比图形
            check_family(family, whole, out)
    for family in require:
        have = set(families.get(family, {}))
        if not have:
            out.append((FAIL, "missing-family", f"目录里没有 {family}-*.svg 这一族文件。"))
            continue
        missing = [v for v in ("color", "black", "white") if v not in have]
        if missing:
            out.append((FAIL, "missing-variant", f"{family} 缺 {'、'.join(missing)} 版；深色底和单色印刷各要一版。"))
    if not any(GUIDE.search(f) and f.lower().endswith((".md", ".html", ".pdf")) for f in os.listdir(root_dir)):
        out.append((WARN, "no-guide", "目录里没有使用说明（LOGO.md、README、guide 之类的 md、html 或 pdf）：净空、最小尺寸、允许的变体和误用清单要和文件放在一起。"))
    rasters = check_rasters(root_dir, out)
    return {"svg": len(svgs), "families": len(families), "rasters": rasters}, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("directory")
    ap.add_argument("--require", nargs="*", default=[], metavar="FAMILY", help="这些族必须有 color、black、white 三个变体")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.directory):
        print(f"不是目录：{a.directory}", file=sys.stderr)
        return 1
    counts, findings = run(a.directory, a.require)
    worst = min((f[0] for f in findings), key=ORDER.index) if findings else OK
    if a.json:
        print(json.dumps({"directory": a.directory, "counts": counts, "status": worst, "findings": findings}, ensure_ascii=False, indent=1))
        return 1 if worst == FAIL else 0
    findings.sort(key=lambda f: (ORDER.index(f[0]), f[2]))
    print(f"\n=== {os.path.basename(os.path.abspath(a.directory))}  {counts['svg']} 个 SVG（{counts['families']} 族），{counts['rasters']} 张位图")
    icon = {FAIL: "✖", WARN: "▲", INFO: "·", OK: "✔"}
    passed = sum(f[0] == OK for f in findings)
    for level, code, msg in findings:
        if level == OK and passed > 12:
            continue
        print(f"  {icon[level]} {level:4s} [{code}] {msg}")
    if passed > 12:
        print(f"  ✔ 另有 {passed} 项通过，没有逐条列出")
    print(f"\n结果：{ {'FAIL': '有没通过项', 'WARN': '有提醒', 'INFO': '有要说明的', 'OK': '没有没通过项'}[worst] }")
    return 1 if worst == FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

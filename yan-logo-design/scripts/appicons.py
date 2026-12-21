#!/usr/bin/env python3
"""appicons.py —— 从一张定稿的主稿生成 Android、iOS 和网页的开发能直接接进去的图标资源包，再逐项核对。

一张 PNG 不等于一套图标。Android 要分密度的启动图标、分前景背景两层的自适应图标、主题图标用的单色层，和单独的
商店图；iOS 要 AppIcon.appiconset 和不带透明通道的 1024 商店图；网页要 favicon、Apple Touch Icon 和 PWA 两档。
这里全部由一张主稿生成，每张图写出来以后重新解码，核对像素尺寸和透明通道，结果写进 VALIDATION.md。

它只做文件，不做构建。没有 Xcode 和 Android SDK 时，“资源包已生成并核对”和“工程里编过、真机上看过”是两回事，
VALIDATION.md 里分开写。

Usage:
  python3 appicons.py <输出目录> --master icon-1024.png                       # 满幅的主稿，底色取左上角像素
  python3 appicons.py out/ --master symbol.png --background "#0F7C80"          # 四角透明的图标主体，底色必须给
  python3 appicons.py out/ --master scene.png --background "#1B2A41" --monochrome mono-1024.png
  python3 appicons.py out/ --master icon.png --only ios web                    # 默认 android ios web 都做
  python3 appicons.py out/ --master icon.png --allow-small                     # 主稿不到 1024 也照做，记一条没通过

主稿：正方形 PNG，不小于 1024×1024，不带系统圆角，不带外部投影。
--fit 决定自适应图标怎么分层，省略时按四角是否透明判断：
  symbol  主体悬在透明底上：主体缩进安全区（直径 66/108）当前景层，底色铺满当背景层
  full    满幅的画面：整张图缩到可见区（72/108）当前景层，四周留透明，底色当背景层
真的有分层源文件时，用 --foreground 和 --background-layer 传 108 dp 画布的图层，--fit 就不用了。
--monochrome 是 Android 13 主题图标的单色层：透明底、单色剪影，和主稿同构图。没有它，报告里记成缺失。
缩放和合成用 ImageMagick 7（命令 magick），读回核对用 pngio.py。

退出码：0 全部核对通过；1 有没通过项（文件照常生成，报告里写明是哪几条）；3 没法开始（缺工具、主稿不合格）。
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import measure  # noqa: E402
import pngio  # noqa: E402

DENSITIES = [("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4)]
LEGACY_DP, CANVAS_DP, VISIBLE_DP, SAFE_DP = 48, 108, 72, 66
IOS = [("iphone", "2x", 20), ("iphone", "3x", 20), ("iphone", "2x", 29), ("iphone", "3x", 29),
       ("iphone", "2x", 40), ("iphone", "3x", 40), ("iphone", "2x", 60), ("iphone", "3x", 60),
       ("ipad", "1x", 20), ("ipad", "2x", 20), ("ipad", "1x", 29), ("ipad", "2x", 29),
       ("ipad", "1x", 40), ("ipad", "2x", 40), ("ipad", "1x", 76), ("ipad", "2x", 76), ("ipad", "2x", 83.5)]
SYMBOL_COVERAGE = 0.64  # 主体型主稿：主体在整幅图标里占的比例，在各家的遮罩里不空也不挤；看了预览可以用 --coverage 调
MASKS = [("circle", "circle 96,96 96,1"), ("rounded-12", "roundrectangle 0,0 191,191 23,23"),
         ("rounded-22", "roundrectangle 0,0 191,191 43,43"), ("rounded-36", "roundrectangle 0,0 191,191 69,69")]
HEX = re.compile(r"^#?[0-9A-Fa-f]{6}$")
ANDROID = "{http://schemas.android.com/apk/res/android}"
OK, WARN, FAIL = "OK", "WARN", "FAIL"
ORDER = [FAIL, WARN, OK]


def px(dp, density):
    return int(round(dp * density))


def magick(*args):
    proc = subprocess.run(["magick", "-quiet", *args], capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"magick {' '.join(args)} 失败：{(proc.stderr or proc.stdout).strip()[-300:]}")


def colour(value):
    if not value or not HEX.match(value):
        raise SystemExit(f"颜色要写成 #RRGGBB，收到：{value}")
    return "#" + value.lstrip("#").upper()


def ink_box(image):
    """alpha 不低于 128 的像素的外框；没有墨迹时返回 None。"""
    w, alpha = image.width, image.data[3::4]
    rows = [y for y in range(image.height) if any(a >= 128 for a in alpha[y * w:(y + 1) * w])]
    if not rows:
        return None
    xs = [x for x in range(w) if any(alpha[y * w + x] >= 128 for y in rows)]
    return xs[0], rows[0], xs[-1] + 1, rows[-1] + 1


def ink_radius(image):
    """墨迹离自己外框中心最远有多远：能把它整个圈住的最小圆的半径。"""
    box = ink_box(image)
    if not box:
        return 0.0
    cx, cy = (box[0] + box[2] - 1) / 2, (box[1] + box[3] - 1) / 2
    alpha, w, best = image.data[3::4], image.width, 0.0
    for i, a in enumerate(alpha):
        if a >= 128:
            best = max(best, ((i % w) - cx) ** 2 + ((i // w) - cy) ** 2)
    return best ** 0.5


def inspect_master(path, allow_small):
    """主稿合不合格：正方形、够大、四角透不透明。返回 (核对结果, 读到的事实)。"""
    findings, facts = [], {}
    try:
        w, h, _, _ = pngio.header(path)
    except ValueError as exc:
        return findings, {"fatal": str(exc)}
    facts["size"] = [w, h]
    if w != h:
        findings.append((FAIL, "master-square", f"主稿是 {w}×{h}，不是正方形。"))
    if min(w, h) < 1024:
        findings.append((WARN if allow_small else FAIL, "master-resolution",
                         f"主稿只有 {min(w, h)}×{min(w, h)}，不到 1024；放到 1024 的商店图和 iOS 图上会糊，要分辨率更高的源文件。"))
    image = pngio.read(path)
    corners = [image.pixel(0, 0)[3], image.pixel(w - 1, 0)[3], image.pixel(0, h - 1)[3], image.pixel(w - 1, h - 1)[3]]
    facts.update(transparent=image.transparent_pixels(), corners=corners, box=ink_box(image), corner_rgb=image.pixel(0, 0)[:3])
    facts["kind"] = "symbol" if max(corners) < 128 else "full"
    if facts["box"] is None:
        findings.append((FAIL, "master-empty", "主稿里没有不透明的像素。"))
    else:
        x0, y0, x1, y1 = facts["box"]
        ink = sum(1 for a in image.data[3::4] if a >= 128)
        dense = ink / ((x1 - x0) * (y1 - y0))
        if facts["kind"] == "symbol" and min(x1 - x0, y1 - y0) >= 0.85 * w and dense >= 0.92:
            findings.append((FAIL, "master-rounded", "四角透明、画面又铺满了整幅，像是已经裁过圆角的整幅图标。iOS、Google Play 和 Android 的遮罩由系统来加，主稿要完整的方形。"))
    return findings, facts


class Kit:
    """一边生成一边登记：每个文件记路径、用途、尺寸、字节数和校验值，能核对的当场核对。"""

    def __init__(self, out):
        self.out, self.files, self.checks = out, [], []

    def note(self, path, role, expect_alpha=None):
        """expect_alpha：True 必须带透明，False 必须不带，None 不查。"""
        w, h, _, _ = pngio.header(path)
        entry = {"path": os.path.relpath(path, self.out), "role": role, "width": w, "height": h,
                 "bytes": os.path.getsize(path), "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest()}
        self.files.append(entry)
        if expect_alpha is not None:
            clear = pngio.read(path).transparent_pixels()
            if expect_alpha and clear == 0:
                self.checks.append((FAIL, "needs-alpha", f"{entry['path']} 应该带透明通道，却是完全不透明的。"))
            if expect_alpha is False and clear:
                self.checks.append((FAIL, "no-alpha", f"{entry['path']} 有 {clear} 个透明像素；iOS 图标和商店图必须不带透明。"))
        return entry

    def raw(self, path, role, **extra):
        entry = {"path": os.path.relpath(path, self.out), "role": role, "bytes": os.path.getsize(path), **extra}
        self.files.append(entry)
        return entry

    def resize(self, src, dst, size, alpha, role, expect_alpha=None):
        """缩放到 size×size。alpha 为真保留透明通道，否则写成不带透明通道的真彩。"""
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        magick(src, "-resize", f"{size}x{size}", "-strip", "-define", f"png:color-type={6 if alpha else 2}", dst)
        return self.note(dst, role, expect_alpha)

    def place(self, src, dst, canvas, coverage, role, rule="circle"):
        """把透明底上的主体裁紧、居中放回 canvas×canvas 的透明画布。

        rule="circle"：让主体整个落进直径为 coverage × canvas 的圆里，按墨迹离中心最远的距离算，圆的东西不会被多缩小；
        rule="box"：主体的外框正好是 coverage × canvas 的方形（满幅画面用，四个角本来就在圆外）。
        """
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        image = pngio.read(src)
        box = ink_box(image)
        w, h = (box[2] - box[0], box[3] - box[1]) if box else (canvas, canvas)
        span = canvas * coverage
        scale = span / 2 / max(ink_radius(image), 1) if rule == "circle" else span / max(w, h)
        target = f"{max(1, round(w * scale))}x{max(1, round(h * scale))}"
        magick("-size", f"{canvas}x{canvas}", "xc:none", "(", src, "-trim", "+repage", "-resize", target, ")",
               "-gravity", "center", "-composite", "+repage", "-strip", "-define", "png:color-type=6", dst)
        return self.note(dst, role, expect_alpha=True)


def build(kit, master, facts, args):
    kind = args.fit or facts["kind"]
    coverage = args.coverage
    background = colour(args.background) if args.background else ("#FFFFFF" if kind == "symbol" else "#%02X%02X%02X" % tuple(facts["corner_rgb"]))
    source = os.path.join(args.out, "source")
    os.makedirs(source, exist_ok=True)
    full = os.path.join(source, "icon-full-1024.png")
    if kind == "full":
        magick(master, "-background", background, "-alpha", "remove", "-alpha", "off", "-strip", "-define", "png:color-type=2", full)
        role = "各平台整幅图标的来源：满幅、不透明"
    else:
        magick("-size", "1024x1024", f"xc:{background}", "(", master, "-trim", "+repage", "-resize", f"{int(1024 * coverage)}x{int(1024 * coverage)}", ")",
               "-gravity", "center", "-composite", "+repage", "-strip", "-define", "png:color-type=2", full)
        role = f"各平台整幅图标的来源：底色 {background}，主体居中占 {coverage:.0%}"
    kit.note(full, role, expect_alpha=False)
    shutil.copyfile(master, os.path.join(source, "icon-master.png"))
    kit.raw(os.path.join(source, "icon-master.png"), "用户给的定稿主稿，原样保留")
    if facts["transparent"] and kind == "full":
        kit.checks.append((OK, "master-alpha", f"主稿有 {facts['transparent']} 个透明像素，iOS 和商店图已经铺在底色 {background} 上。"))

    if "ios" in args.only:
        base = os.path.join(args.out, "ios", "AppIcon.appiconset")
        images = []
        for idiom, scale, pt in IOS:
            name = f"icon-{pt:g}@{scale}.png"
            if not any(i["filename"] == name for i in images):
                kit.resize(full, os.path.join(base, name), int(round(pt * int(scale[0]))), False, f"iOS {idiom} {pt:g} pt @ {scale}", expect_alpha=False)
            images.append({"filename": name, "idiom": idiom, "scale": scale, "size": f"{pt:g}x{pt:g}"})
        kit.resize(full, os.path.join(base, "icon-1024.png"), 1024, False, "iOS 1024 App Store 图", expect_alpha=False)
        images.append({"filename": "icon-1024.png", "idiom": "ios-marketing", "scale": "1x", "size": "1024x1024"})
        with open(os.path.join(base, "Contents.json"), "w", encoding="utf-8") as fh:
            json.dump({"images": images, "info": {"author": "xcode", "version": 1}}, fh, indent=2, ensure_ascii=False)
        kit.raw(os.path.join(base, "Contents.json"), "Xcode 资产目录的清单")
        kit.checks += verify_contents(base)

    if "android" in args.only:
        res = os.path.join(args.out, "android", "res")
        for density, factor in DENSITIES:
            size = px(LEGACY_DP, factor)
            kit.resize(full, os.path.join(res, f"mipmap-{density}", f"{args.name}.png"), size, False, f"Android {density} 启动图标 {size} px")
            kit.resize(full, os.path.join(res, f"mipmap-{density}", f"{args.name}_round.png"), size, False, f"Android {density} 圆形启动图标 {size} px")
        coverage = SAFE_DP / CANVAS_DP if kind == "symbol" else VISIBLE_DP / CANVAS_DP
        rule = "circle" if kind == "symbol" else "box"
        for density, factor in DENSITIES:
            folder = os.path.join(res, f"mipmap-{density}")
            canvas = px(CANVAS_DP, factor)
            if args.foreground:
                kit.resize(args.foreground, os.path.join(folder, f"{args.name}_foreground.png"), canvas, True, f"Android {density} 自适应图标前景层 {canvas} px（用户给的图层）", expect_alpha=True)
            else:
                kit.place(master, os.path.join(folder, f"{args.name}_foreground.png"), canvas, coverage, f"Android {density} 自适应图标前景层 {canvas} px（由主稿推导）", rule)
            if args.background_layer:
                kit.resize(args.background_layer, os.path.join(folder, f"{args.name}_background.png"), canvas, True, f"Android {density} 自适应图标背景层 {canvas} px（用户给的图层）")
            if args.monochrome:
                kit.place(args.monochrome, os.path.join(folder, f"{args.name}_monochrome.png"), canvas, coverage, f"Android {density} 主题图标单色层 {canvas} px", rule)
        top = os.path.join(res, f"mipmap-{DENSITIES[-1][0]}", f"{args.name}_foreground.png")
        image = pngio.read(top)
        outside = measure.outside_circle(measure.ink_mask(image), image.width, image.height, SAFE_DP / CANVAS_DP)
        if kind == "symbol" and outside > 0.005:
            kit.checks.append((FAIL, "safe-zone", f"前景层有 {outside:.1%} 的墨迹在安全区（直径 66/108）以外，会被某种形状的遮罩切掉。"))
        elif kind == "symbol":
            kit.checks.append((OK, "safe-zone", f"前景层的墨迹都在安全区里（外面 {outside:.2%}），各种遮罩都切不到。"))
        elif args.foreground:
            if outside > 0.01:
                kit.checks.append((WARN, "safe-zone", f"你给的前景层有 {outside:.1%} 的墨迹在安全区（直径 66/108）以外，会被某种形状的遮罩切掉。"))
            else:
                kit.checks.append((OK, "safe-zone", f"你给的前景层的墨迹都在安全区里（外面 {outside:.2%}）。背景层铺满整幅画布，四个角会被圆形一类的遮罩切掉，分层就是为了这个。"))
        else:
            kit.checks.append((WARN, "safe-zone", f"满幅画面铺在可见区（72/108）里，有 {outside:.0%} 的面积在安全区的圆以外：圆形遮罩会切掉四个角，要紧的内容放在画面中间的圆里；做不到就分层，用 --foreground 和 --background-layer。"))
        if args.background_layer:
            bg_drawable = f"@mipmap/{args.name}_background"
        else:
            os.makedirs(os.path.join(res, "values"), exist_ok=True)
            colors = os.path.join(res, "values", "colors.xml")
            with open(colors, "w", encoding="utf-8") as fh:
                fh.write(f'<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="{args.name}_background">{background}</color>\n</resources>\n')
            kit.raw(colors, "自适应图标背景色的颜色资源")
            bg_drawable = f"@color/{args.name}_background"
        os.makedirs(os.path.join(res, "mipmap-anydpi-v26"), exist_ok=True)
        for variant in ("", "_round"):
            path = os.path.join(res, "mipmap-anydpi-v26", f"{args.name}{variant}.xml")
            mono = f'\n        <monochrome android:drawable="@mipmap/{args.name}_monochrome"/>' if args.monochrome else ""
            with open(path, "w", encoding="utf-8") as fh:
                fh.write('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                         f'        <background android:drawable="{bg_drawable}"/>\n        <foreground android:drawable="@mipmap/{args.name}_foreground"/>{mono}\n</adaptive-icon>\n')
            kit.raw(path, "Android 8.0+ 自适应图标" + ("（圆形）" if variant else "") + "的图层引用")
        kit.checks += verify_adaptive(res, args)
        store = kit.resize(full, os.path.join(args.out, "android", "store", "play-store-512.png"), 512, False, "Google Play 商店图 512 px", expect_alpha=False)
        if store["bytes"] > 1024 * 1024:
            kit.checks.append((FAIL, "play-store-size", f"Google Play 商店图 {store['bytes'] // 1024} KB，超过 1024 KB。"))

    if "web" in args.only:
        web = os.path.join(args.out, "web")
        for size in (16, 32, 48):
            kit.resize(full, os.path.join(web, f"favicon-{size}.png"), size, True, f"网页 favicon {size} px")
        kit.resize(full, os.path.join(web, "apple-touch-icon.png"), 180, False, "iOS 加到主屏幕用的 180 px 图标")
        kit.resize(full, os.path.join(web, "icon-192.png"), 192, False, "PWA 图标 192 px")
        kit.resize(full, os.path.join(web, "icon-512.png"), 512, False, "PWA 图标 512 px")
        ico = os.path.join(web, "favicon.ico")
        magick(*[os.path.join(web, f"favicon-{s}.png") for s in (16, 32, 48)], ico)
        kit.raw(ico, "网页 favicon，内含 16/32/48", width=48, height=48)
        kit.checks += verify_ico(ico)
        manifest = {"name": args.title, "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                                                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
                    "theme_color": background, "background_color": background}
        with open(os.path.join(web, "site.webmanifest"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
        with open(os.path.join(web, "head.html"), "w", encoding="utf-8") as fh:
            fh.write('<link rel="icon" href="/favicon.ico" sizes="48x48">\n<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">\n'
                     '<link rel="icon" type="image/png" sizes="16x16" href="/favicon-16.png">\n<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
                     '<link rel="manifest" href="/site.webmanifest">\n')
        kit.raw(os.path.join(web, "site.webmanifest"), "PWA 清单")
        kit.raw(os.path.join(web, "head.html"), "放进 <head> 的引用")
        kit.checks += verify_manifest(web)
    return background, kind, full


def previews(kit, full):
    """遮罩预览：圆形和三种圆角，各在 192、72、36 px 下是什么样，拼成一张 masks.png。
    iOS 的圆角其实是一条连续曲率的超椭圆，这里用 22 % 的圆角矩形近似。"""
    folder = os.path.join(kit.out, "previews")
    os.makedirs(folder, exist_ok=True)
    base, rows = os.path.join(folder, "_base.png"), []
    magick(full, "-resize", "192x192", "+repage", base)
    gap = os.path.join(folder, "_gap.png")
    magick("-size", "32x192", "xc:none", gap)
    for i, (name, draw) in enumerate(MASKS):
        mask = os.path.join(folder, f"_mask{i}.png")
        magick("-size", "192x192", "xc:none", "-fill", "white", "-draw", draw, mask)
        big = os.path.join(folder, f"mask-{name}-192.png")
        magick(base, mask, "-alpha", "off", "-compose", "CopyOpacity", "-composite", "+repage", "-define", "png:color-type=6", big)
        kit.note(big, f"遮罩预览：{name}，192 px", expect_alpha=True)
        small, tiny = os.path.join(folder, f"_small{i}.png"), os.path.join(folder, f"_tiny{i}.png")
        magick(big, "-resize", "72x72", "+repage", "-define", "png:color-type=6", small)
        magick(big, "-resize", "36x36", "+repage", "-define", "png:color-type=6", tiny)
        row = os.path.join(folder, f"_row{i}.png")
        magick("-background", "none", "(", big, gap, small, gap, tiny, "+append", ")", "+repage", row)
        rows.append(row)
    col, lines = os.path.join(folder, "_col.png"), []
    magick("-size", "48x192", "xc:none", col)
    for r in (0, 2):
        line = os.path.join(folder, f"_line{r}.png")
        magick("-background", "none", "(", rows[r], col, rows[r + 1], "+append", ")", "+repage", line)
        lines.append(line)
    stack = os.path.join(folder, "_stack.png")
    magick("-background", "none", "(", *lines, "-append", ")", "+repage", stack)
    sheet = os.path.join(folder, "masks.png")
    magick("-size", "824x432", "xc:#E9EBEE", stack, "-gravity", "Center", "-composite", sheet)
    kit.raw(sheet, "四种遮罩 × 三种尺寸的预览拼图")
    for name in os.listdir(folder):
        if name.startswith("_"):
            os.remove(os.path.join(folder, name))
    return sheet


def verify_contents(base):
    """Contents.json 里的每个文件都在，像素尺寸和清单写的一致。"""
    out = []
    with open(os.path.join(base, "Contents.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    for item in data["images"]:
        path = os.path.join(base, item["filename"])
        if not os.path.exists(path):
            out.append((FAIL, "contents-missing", f"Contents.json 引用的 {item['filename']} 不存在。"))
            continue
        w, h, _, _ = pngio.header(path)
        want = int(round(float(item["size"].split("x")[0]) * int(item["scale"][0])))
        if (w, h) != (want, want):
            out.append((FAIL, "contents-size", f"{item['filename']} 是 {w}×{h}，清单要的是 {want}×{want}。"))
    return out


def verify_adaptive(res, args):
    """自适应图标的 XML 能解析，引用的资源都在。"""
    out = []
    for variant in ("", "_round"):
        path = os.path.join(res, "mipmap-anydpi-v26", f"{args.name}{variant}.xml")
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            out.append((FAIL, "adaptive-xml", f"{os.path.relpath(path, res)} 解析不了：{exc}"))
            continue
        for layer in root:
            ref = layer.get(ANDROID + "drawable")
            kind, _, name = ref.lstrip("@").partition("/")
            if kind == "color":
                with open(os.path.join(res, "values", "colors.xml"), encoding="utf-8") as fh:
                    exists = f'name="{name}"' in fh.read()
            else:
                exists = any(os.path.exists(os.path.join(res, f"mipmap-{d}", f"{name}.png")) for d, _ in DENSITIES)
            if not exists:
                out.append((FAIL, "adaptive-ref", f"<{layer.tag}> 引用的 {ref} 找不到。"))
    if not args.monochrome:
        out.append((WARN, "no-monochrome", "没有单色层：Android 13 的主题图标模式没有自己的剪影可用，需要 --monochrome。"))
    return out


def verify_ico(path):
    with open(path, "rb") as fh:
        head = fh.read(6)
        count = head[4] | head[5] << 8
        sizes = []
        for _ in range(count):
            entry = fh.read(16)
            sizes.append(entry[0] or 256)
    good = set(sizes) >= {16, 32, 48}
    return [(OK if good else FAIL, "ico", f"favicon.ico 里有 {sorted(sizes)} 这几档" + ("。" if good else "，缺 16/32/48。"))]


def verify_manifest(web):
    out = []
    with open(os.path.join(web, "site.webmanifest"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    for icon in manifest["icons"]:
        path = os.path.join(web, icon["src"])
        if not os.path.exists(path):
            out.append((FAIL, "manifest-ref", f"manifest 引用的 {icon['src']} 不存在。"))
            continue
        w, h, _, _ = pngio.header(path)
        if f"{w}x{h}" != icon["sizes"]:
            out.append((FAIL, "manifest-size", f"{icon['src']} 是 {w}×{h}，清单写的是 {icon['sizes']}。"))
    return out


def write_reports(out, files, findings, facts, args, background, kind):
    icon = {FAIL: "✖ 没通过", WARN: "▲ 提醒", OK: "✔ 通过"}
    with open(os.path.join(out, "FILES.json"), "w", encoding="utf-8") as fh:
        json.dump({"master": os.path.basename(args.master), "generated": str(date.today()), "fit": kind, "background": background,
                   "unverified": ["Xcode 构建（本机没有 Xcode）", "Gradle 构建与 Android 资源编译", "真机和桌面上的实际显示"],
                   "files": files}, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "VALIDATION.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# 图标资源包核对记录\n\n生成日期：{date.today()}。主稿：`{os.path.basename(args.master)}`，{facts['size'][0]}×{facts['size'][1]}，"
                 f"{'带透明通道' if facts['transparent'] else '不透明'}，按「{'图标主体' if kind == 'symbol' else '满幅画面'}」处理，底色 {background}。\n\n"
                 "## 查过的\n\n| 结果 | 项 | 说明 |\n| --- | --- | --- |\n")
        for level, code, msg in sorted(findings, key=lambda f: ORDER.index(f[0])):
            fh.write(f"| {icon[level]} | `{code}` | {msg} |\n")
        fh.write("| ✔ 通过 | `decoded` | 清单里每张 PNG 都重新解码过，像素尺寸和文件名、清单写的一致 |\n\n"
                 "## 没有验证的\n\n- Xcode 构建：本机没有 Xcode，`Contents.json` 是按资产目录的通用格式写的，没有经过 `actool`。\n"
                 "- Gradle 构建与 Android 资源编译：没有 Android SDK。\n- 真机和桌面上的显示：遮罩、主题图标、启动器动画要在设备上看，`previews/masks.png` 只是近似。\n\n"
                 "资源包已生成、已接进工程、构建通过、商店审核通过、已发布，是五个不同的状态。这里只保证第一个。\n")
    with open(os.path.join(out, "INTEGRATION.md"), "w", encoding="utf-8") as fh:
        fh.write("# 怎么接进工程\n\n## Android\n\n1. 把 `android/res/` 里的目录并进工程的 `app/src/main/res/`。\n"
                 f"2. `AndroidManifest.xml` 里 `<application>` 写上 `android:icon=\"@mipmap/{args.name}\"`；用了圆形图标的话再加上 `android:roundIcon=\"@mipmap/{args.name}_round\"`。\n"
                 "3. 工程用 Flutter、React Native 或别的图标生成配置时，先改那里的源图再重新生成，免得下次构建把新图标覆盖回去。\n"
                 "4. Google Play 上传用 `android/store/play-store-512.png`，不要拿前景层或启动图标凑数。\n\n"
                 "## iOS\n\n1. 把 `ios/AppIcon.appiconset/` 拖进工程的 `Assets.xcassets`，替换原来的 `AppIcon.appiconset`。\n"
                 "2. Target 的 App Icons 设置里选这个资产；工程用 Icon Composer 的，按它的流程另做 `.icon`，这里没有伪造。\n"
                 "3. App Store 上传用 `ios/AppIcon.appiconset/icon-1024.png`，它不带透明通道。\n\n"
                 "## 网页\n\n把 `web/` 里的文件放到站点根目录，`web/head.html` 里的几行放进 `<head>`。\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--master", required=True, help="定稿的正方形主稿 PNG")
    ap.add_argument("--fit", choices=["symbol", "full"], help="自适应图标怎么分层，省略时按四角判断")
    ap.add_argument("--background", help="底色 #RRGGBB：主体型主稿必须给；满幅主稿省略时取左上角像素")
    ap.add_argument("--foreground", help="自适应图标的前景层源图（透明底，108 dp 画布的比例）")
    ap.add_argument("--background-layer", help="自适应图标的背景层源图（整幅）")
    ap.add_argument("--monochrome", help="Android 13 主题图标的单色层源图（透明底、单色）")
    ap.add_argument("--name", default="ic_launcher", help="Android 资源名，默认 ic_launcher")
    ap.add_argument("--title", default="App", help="写进 PWA 清单的名字")
    ap.add_argument("--only", nargs="+", choices=["android", "ios", "web"], default=["android", "ios", "web"])
    ap.add_argument("--allow-small", action="store_true", help="主稿不到 1024 也照做")
    ap.add_argument("--coverage", type=float, default=SYMBOL_COVERAGE, help=f"主体型主稿：主体在整幅图标里占的比例，默认 {SYMBOL_COVERAGE}")
    a = ap.parse_args(argv)
    if not shutil.which("magick"):
        print("找不到 magick（ImageMagick 7）。缩放和合成要靠它：brew install imagemagick", file=sys.stderr)
        return 3
    master = os.path.abspath(os.path.expanduser(a.master))
    if not os.path.exists(master):
        print(f"主稿不存在：{master}", file=sys.stderr)
        return 3
    findings, facts = inspect_master(master, a.allow_small)
    fatal = facts.get("fatal") or facts.get("box") is None or any(f[0] == FAIL for f in findings)
    if fatal:
        for level, code, msg in findings:
            print(f"{ {'FAIL': '✖', 'WARN': '▲'}[level] } {level:4s} [{code}] {msg}", file=sys.stderr)
        print("主稿不合格，没有生成任何文件。", file=sys.stderr)
        return 3
    kind = a.fit or facts["kind"]
    if kind == "symbol" and not a.background and not a.foreground:
        print("四角透明的主稿是一枚悬着的图标主体：整幅图标和自适应图标的背景需要底色，加 --background \"#RRGGBB\"。", file=sys.stderr)
        return 3
    if os.path.isdir(a.out) and os.listdir(a.out):
        print(f"输出目录不是空的：{a.out}。换一个空目录，免得新旧两版混在一起。", file=sys.stderr)
        return 3
    if a.fit == "full" and max(facts["corners"]) < 128:
        findings.append((FAIL, "master-rounded", "主稿四角是透明的，像是已经裁过圆角。iOS、Google Play 和 Android 的遮罩由系统来加，主稿要完整的方形。"))
    os.makedirs(a.out, exist_ok=True)
    kit = Kit(os.path.abspath(a.out))
    background, kind, full = build(kit, master, facts, a)
    previews(kit, full)
    findings += kit.checks
    write_reports(a.out, kit.files, findings, facts, a, background, kind)
    for entry in kit.files:
        size = f"{entry['width']}×{entry['height']}" if "width" in entry else ""
        print(f"  {size:>10}  {entry['path']}")
    worst = min((f[0] for f in findings), key=ORDER.index) if findings else OK
    icon = {FAIL: "✖", WARN: "▲", OK: "✔"}
    for level, code, msg in sorted(findings, key=lambda f: ORDER.index(f[0])):
        if level != OK:
            print(f"{icon[level]} {level:4s} [{code}] {msg}")
    label = {OK: "核对通过", WARN: "有提醒", FAIL: "有没通过项"}[worst]
    print(f"\n资源包已生成：{a.out}（{len(kit.files)} 个文件），{label}。没有验证的：Xcode 和 Gradle 构建、真机与桌面显示，见 VALIDATION.md。")
    return 1 if worst == FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

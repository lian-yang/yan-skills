#!/usr/bin/env swift
// wordmark.swift —— 把一行文字按指定字体排好，输出只有轮廓路径的 SVG，给字标和字母标用。
//
// 终稿里不能有 <text>：换一台机器，字体就变了。这个脚本在 macOS 上用 CoreText 排版（带字距表），
// 把每个字形取成路径写进 SVG，文件从此不依赖任何字体。字形来自字体文件，轮廓输出不涉及字体程序的再分发，
// 但字体本身的许可要允许把它用于商标，这一条脚本查不了，交付时自己核对。
//
// 用法：
//   swift wordmark.swift --list [关键词]                       列出可用字体：家族名 + 各字重的 PostScript 名
//   swift wordmark.swift --font "Avenir Next" --text Harbor --cap 112 --out wordmark.svg
//   swift wordmark.swift --font AvenirNext-DemiBold --text Harbor --size 200 --tracking -8 --merge
//   swift wordmark.swift --font ~/Fonts/Licenced.otf --text Harbor --out w.svg   字体文件也可以
//
// 退出码：0 正常；2 有字缺字形、被系统换成别的字体，或没找到要的字体（文件照常写出，不能直接当终稿）；1 参数或运行错误。

import AppKit
import CoreGraphics
import CoreText
import Foundation

func fail(_ msg: String, code: Int32 = 1) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(code)
}

// ---------- 参数 ----------
var flags = Set<String>()
var opts: [String: String] = [:]
var listQuery: String?
let noValue: Set<String> = ["merge", "no-kern", "json", "upper", "lower"]
var args = Array(CommandLine.arguments.dropFirst())
var i = 0
while i < args.count {
    let a = args[i]
    if a == "--list" {
        if i + 1 < args.count, !args[i + 1].hasPrefix("--") { listQuery = args[i + 1]; i += 1 } else { listQuery = "" }
    } else if a.hasPrefix("--") {
        let key = String(a.dropFirst(2))
        if noValue.contains(key) { flags.insert(key) } else {
            guard i + 1 < args.count, !args[i + 1].hasPrefix("--") else { fail("缺参数值：\(a)") }
            opts[key] = args[i + 1]
            i += 1
        }
    } else { fail("不认识的参数：\(a)") }
    i += 1
}

func num(_ key: String, _ fallback: CGFloat) -> CGFloat {
    guard let raw = opts[key] else { return fallback }
    guard let v = Double(raw) else { fail("--\(key) 要一个数字，收到：\(raw)") }
    return CGFloat(v)
}

// ---------- 列字体 ----------
if let q = listQuery {
    let fm = NSFontManager.shared
    for fam in fm.availableFontFamilies.sorted() where q.isEmpty || fam.lowercased().contains(q.lowercased()) {
        let names = (fm.availableMembers(ofFontFamily: fam) ?? []).compactMap { $0.first as? String }
        print("\(fam)\t\(names.joined(separator: ", "))")
    }
    exit(0)
}

guard let spec = opts["font"] else { fail("要用 --font 给出字体家族名、PostScript 名或字体文件路径；先看有哪些：--list [关键词]") }
guard let text = opts["text"], !text.isEmpty else { fail("要用 --text 给出要转成轮廓的文字") }
if flags.contains("upper") { opts["text"] = text.uppercased() }
if flags.contains("lower") { opts["text"] = text.lowercased() }
let outText = opts["text"] ?? text

// ---------- 取字体 ----------
let size = num("size", 100)
var problems: [String] = []
var font: CTFont
var fromFile = false
let path = (spec as NSString).expandingTildeInPath
var isDir: ObjCBool = false
if FileManager.default.fileExists(atPath: path, isDirectory: &isDir), !isDir.boolValue {
    fromFile = true
    guard let descs = CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: path) as CFURL) as? [CTFontDescriptor],
          let d = descs.first else { fail("没法从文件创建字体：\(path)") }
    font = CTFontCreateWithFontDescriptor(d, size, nil)
} else {
    font = CTFontCreateWithName(spec as CFString, size, nil)
    let fam = CTFontCopyFamilyName(font) as String
    let ps = CTFontCopyPostScriptName(font) as String
    let want = spec.lowercased()
    if !(fam.lowercased().contains(want) || ps.lowercased().contains(want)) {
        problems.append("没找到字体「\(spec)」，CoreText 换成了 \(fam)（\(ps)）")
    }
}

// --cap N：让大写字高正好等于 N 个单位
if opts["cap"] != nil {
    let want = num("cap", 0)
    let capAt = CTFontGetCapHeight(font) / size
    guard capAt > 0 else { fail("这款字体读不出大写字高，--cap 用不了，改用 --size") }
    font = CTFontCreateCopyWithAttributes(font, want / capAt, nil, nil)
}
let fontSize = CTFontGetSize(font)
let psName = CTFontCopyPostScriptName(font) as String
let family = CTFontCopyFamilyName(font) as String

// ---------- 排版 ----------
var attrs: [NSAttributedString.Key: Any] = [.font: font]
if opts["tracking"] != nil { attrs[.tracking] = num("tracking", 0) }   // 每个字后面加的间距，单位和字号一样
if flags.contains("no-kern") { attrs[.kern] = 0.0 }                     // 默认用字体自带的字距表
let line = CTLineCreateWithAttributedString(NSAttributedString(string: outText, attributes: attrs))
let runs = CTLineGetGlyphRuns(line) as? [CTRun] ?? []

func fmt(_ v: CGFloat) -> String {
    var s = String(format: "%.2f", v)
    while s.hasSuffix("0") { s.removeLast() }
    if s.hasSuffix(".") { s.removeLast() }
    return s == "-0" ? "0" : s
}
func pt(_ p: CGPoint, _ tx: (CGPoint) -> CGPoint) -> String { "\(fmt(tx(p).x)) \(fmt(tx(p).y))" }

typealias Glyph = (label: String, path: CGPath)
var glyphs: [Glyph] = []
var box = CGRect.null
var covered = Set<Character>()
for run in runs {
    let n = CTRunGetGlyphCount(run)
    guard n > 0 else { continue }
    var gl = [CGGlyph](repeating: 0, count: n)
    var pos = [CGPoint](repeating: .zero, count: n)
    var idx = [CFIndex](repeating: 0, count: n)
    CTRunGetGlyphs(run, CFRangeMake(0, n), &gl)
    CTRunGetPositions(run, CFRangeMake(0, n), &pos)
    CTRunGetStringIndices(run, CFRangeMake(0, n), &idx)
    let runAttrs = CTRunGetAttributes(run) as NSDictionary
    let runFont = (runAttrs[kCTFontAttributeName as NSString] as! CTFont?) ?? font
    let runPS = CTFontCopyPostScriptName(runFont) as String
    for k in 0..<n {
        let start = outText.index(outText.startIndex, offsetBy: idx[k])
        let end = idx[k] + 1 < outText.count ? outText.index(start, offsetBy: 1) : outText.endIndex
        let ch = String(outText[start..<end])
        covered.insert(outText[start])
        if runPS != psName {
            problems.append("「\(ch)」不在 \(psName) 里，系统用 \(runPS) 补的；换一款带这个字的字体")
        }
        guard let p = CTFontCreatePathForGlyph(runFont, gl[k], nil) else { continue }   // 空格没有轮廓
        var shift = CGAffineTransform(translationX: pos[k].x, y: pos[k].y)
        let moved = p.copy(using: &shift) ?? p
        box = box.union(moved.boundingBoxOfPath)
        glyphs.append((ch, moved))
    }
}
guard !glyphs.isEmpty, !box.isNull else { fail("这段文字没有可用的轮廓：\(outText)") }

// ---------- 写 SVG（y 轴翻下来，左上角做原点）----------
let pad = num("pad", 0)
let width = box.width + pad * 2
let height = box.height + pad * 2
let tx: (CGPoint) -> CGPoint = { CGPoint(x: $0.x - box.minX + pad, y: box.maxY - $0.y + pad) }
func data(_ path: CGPath) -> String {
    var d: [String] = []
    path.applyWithBlock { el in
        let e = el.pointee
        let p = e.points
        switch e.type {
        case .moveToPoint: d.append("M" + pt(p[0], tx))
        case .addLineToPoint: d.append("L" + pt(p[0], tx))
        case .addQuadCurveToPoint: d.append("Q" + pt(p[0], tx) + " " + pt(p[1], tx))
        case .addCurveToPoint: d.append("C" + pt(p[0], tx) + " " + pt(p[1], tx) + " " + pt(p[2], tx))
        case .closeSubpath: d.append("Z")
        default: break
        }
    }
    return d.joined(separator: " ")
}
let fill = opts["fill"] ?? "#111111"
func esc(_ s: String) -> String {
    s.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;").replacingOccurrences(of: ">", with: "&gt;")
}
var body: [String] = []
if flags.contains("merge") {
    body.append("  <path d=\"\(glyphs.map { data($0.path) }.joined(separator: " "))\"/>")
} else {
    for (n, g) in glyphs.enumerated() {
        let safe = g.label.unicodeScalars.allSatisfy { CharacterSet.alphanumerics.contains($0) } ? g.label : "u\(g.label.unicodeScalars.first!.value)"
        body.append("  <path id=\"g\(n)-\(safe)\" d=\"\(data(g.path))\"/>")
    }
}
let svg = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 \(fmt(width)) \(fmt(height))" width="\(fmt(width))" height="\(fmt(height))" role="img" aria-labelledby="title">
  <title id="title">\(esc(outText))</title>
  <g id="wordmark" fill="\(fill)">
\(body.joined(separator: "\n"))
  </g>
</svg>
"""

if let out = opts["out"] {
    do { try svg.write(toFile: (out as NSString).expandingTildeInPath, atomically: true, encoding: .utf8) }
    catch { fail("写不了 \(out)：\(error)") }
} else { print(svg) }

// ---------- 回报 ----------
let capHeight = CTFontGetCapHeight(font)
var xHeight: CGFloat = 0
let xChars: [UniChar] = Array("x".utf16)
var xGlyph = CGGlyph()
if CTFontGetGlyphsForCharacters(font, xChars, &xGlyph, 1), let xp = CTFontCreatePathForGlyph(font, xGlyph, nil) {
    xHeight = xp.boundingBoxOfPath.maxY
}
let report: [String: Any] = [
    "font": psName, "family": family, "requested": spec, "fromFile": fromFile, "fontSize": fontSize,
    "text": outText, "glyphs": glyphs.count, "width": width, "height": height, "pad": pad,
    "capHeight": capHeight, "xHeight": xHeight, "ascender": CTFontGetAscent(font), "descender": CTFontGetDescent(font),
    "baselineY": box.maxY + pad, "capLineY": box.maxY - capHeight + pad, "xLineY": box.maxY - xHeight + pad,
    "kerning": flags.contains("no-kern") ? false : true, "tracking": opts["tracking"] != nil ? num("tracking", 0) : 0,
    "problems": problems,
]
if flags.contains("json") || opts["out"] != nil {
    let json = try! JSONSerialization.data(withJSONObject: report, options: [.sortedKeys])
    print(String(data: json, encoding: .utf8)!)
}
for p in problems { FileHandle.standardError.write((p + "\n").data(using: .utf8)!) }
exit(problems.count > 0 ? 2 : 0)

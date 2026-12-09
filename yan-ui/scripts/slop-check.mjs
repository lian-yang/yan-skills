#!/usr/bin/env node
// AI 味自查脚本：通过 DOM 与计算样式检测常见通用模板线索，供主 Agent 结合截图复核。
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { computeSharedRoot, getUpstreamDir, openPage } from "./browser.mjs";

const HELP = `AI 味自查（slop-check）：检查页面是否带有常见的“AI 通用模板”视觉与结构线索。
说明：检出的每条结果都是供人工/主 Agent 对照截图核验的线索，不是机械定论。

用法：
  node scripts/slop-check.mjs <页面...> [选项]

示例：
  node scripts/slop-check.mjs index.html
  node scripts/slop-check.mjs page1.html page2.html --size desktop,mobile --out ./audit
  node scripts/slop-check.mjs http://127.0.0.1:3000 --size desktop --json

选项：
  --size <尺寸,...>   检查视口尺寸，默认 desktop,mobile
                      支持 desktop (1440x900)、mobile/phone (390x844) 或 宽x高（如 1280x800）
  --json              以 JSON 格式输出结果到标准输出
  --out <目录>        将 JSON 结果写入 <目录>/slop.json（同时保留终端输出）
  --wait <毫秒>       页面加载和字体就绪后的额外等待毫秒数，默认 600
  --help, -h          显示本帮助信息

返回码：
  0  检测顺利完成（即使检出多条线索也返回 0）
  1  参数错误、找不到文件/上游模块或浏览器启动失败`;

function fail(message) {
  console.error(`slop-check 错误：${message}`);
  process.exit(1);
}

function parseSizes(raw) {
  const presets = {
    desktop: { name: "desktop", width: 1440, height: 900 },
    mobile: { name: "mobile", width: 390, height: 844 },
    phone: { name: "mobile", width: 390, height: 844 },
  };
  const seen = new Set();
  const out = [];
  for (const token of raw.split(",").map((s) => s.trim()).filter(Boolean)) {
    const key = token.toLowerCase();
    let item;
    if (presets[key]) {
      item = { ...presets[key] };
    } else {
      const m = key.match(/^(\d+)x(\d+)$/);
      if (!m || Number(m[1]) < 1 || Number(m[2]) < 1) {
        fail(`无法识别的视口尺寸「${token}」；请使用 desktop、mobile 或 宽x高（例如 --size desktop,mobile 或 --size 1280x800）。`);
      }
      item = { name: `${m[1]}x${m[2]}`, width: Number(m[1]), height: Number(m[2]) };
    }
    const id = `${item.width}x${item.height}`;
    if (!seen.has(id)) {
      seen.add(id);
      out.push(item);
    }
  }
  if (!out.length) fail("--size 至少需要一个有效尺寸，例如 --size desktop,mobile。");
  return out;
}

function parseArgs(argv) {
  if (!argv.length) {
    console.log(HELP);
    process.exit(1);
  }
  if (argv.includes("--help") || argv.includes("-h")) {
    console.log(HELP);
    process.exit(0);
  }

  const pages = [];
  let sizeRaw = "desktop,mobile";
  let json = false;
  let outDir = null;
  let wait = 600;

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "--json") {
      json = true;
    } else if (arg === "--size" || arg.startsWith("--size=")) {
      const val = arg.includes("=") ? arg.slice(arg.indexOf("=") + 1) : argv[++i];
      if (!val || val.startsWith("--")) fail("--size 需要一个值，例如 --size desktop,mobile。");
      sizeRaw = val;
    } else if (arg === "--out" || arg.startsWith("--out=")) {
      const val = arg.includes("=") ? arg.slice(arg.indexOf("=") + 1) : argv[++i];
      if (!val || val.startsWith("--")) fail("--out 需要一个输出目录，例如 --out ./shots。");
      outDir = val;
    } else if (arg === "--wait" || arg.startsWith("--wait=")) {
      const val = arg.includes("=") ? arg.slice(arg.indexOf("=") + 1) : argv[++i];
      if (!val || !/^\d+(?:\.\d+)?$/.test(val)) fail(`--wait 需要非负毫秒数，收到「${val ?? ""}」；例如 --wait 600。`);
      wait = Number(val);
    } else if (arg.startsWith("-")) {
      fail(`不认识的选项「${arg}」；运行 --help 查看可用参数。`);
    } else {
      pages.push(arg);
    }
  }

  if (!pages.length) fail("缺少要检查的页面路径或 URL；例如 node scripts/slop-check.mjs index.html。");
  return { pages, sizes: parseSizes(sizeRaw), json, outDir, wait };
}

// ---------- 在页面内一次性执行的检测函数（严禁引用外部变量） ----------
function inspectPageInBrowser() {
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "HEAD", "META", "LINK", "TITLE", "BR", "WBR"]);

  // 1x1 画布用于把任意 CSS 颜色（含 oklch/hsl/命名色）统一转换成 RGBA。
  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const colorCache = new Map();

  function toRgba(str) {
    if (!str || str === "transparent" || str === "none") return { r: 0, g: 0, b: 0, a: 0 };
    if (colorCache.has(str)) return colorCache.get(str);
    const m = str.match(/^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+)(%?))?\s*\)$/i);
    if (m) {
      let a = 1;
      if (m[4] !== undefined) a = m[5] ? parseFloat(m[4]) / 100 : parseFloat(m[4]);
      const c = { r: Number(m[1]), g: Number(m[2]), b: Number(m[3]), a: Math.max(0, Math.min(1, a)) };
      colorCache.set(str, c);
      return c;
    }
    if (!ctx) return { r: 0, g: 0, b: 0, a: 0 };
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "rgba(0,0,0,0)";
    ctx.fillStyle = str;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    const c = { r: d[0], g: d[1], b: d[2], a: d[3] / 255 };
    colorCache.set(str, c);
    return c;
  }

  function rgbToHsl(r, g, b) {
    const rn = r / 255;
    const gn = g / 255;
    const bn = b / 255;
    const max = Math.max(rn, gn, bn);
    const min = Math.min(rn, gn, bn);
    const l = (max + min) / 2;
    let h = 0;
    let s = 0;
    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === rn) h = ((gn - bn) / d + (gn < bn ? 6 : 0)) * 60;
      else if (max === gn) h = ((bn - rn) / d + 2) * 60;
      else h = ((rn - gn) / d + 4) * 60;
    }
    return { h, s: s * 100, l: l * 100 };
  }

  function colorDist(a, b) {
    return Math.hypot(a.r - b.r, a.g - b.g, a.b - b.b);
  }

  const styleMap = new WeakMap();
  const rectMap = new WeakMap();
  function cs(el) {
    let s = styleMap.get(el);
    if (!s) {
      s = getComputedStyle(el);
      styleMap.set(el, s);
    }
    return s;
  }
  function rectOf(el) {
    let r = rectMap.get(el);
    if (!r) {
      r = el.getBoundingClientRect();
      rectMap.set(el, r);
    }
    return r;
  }

  function effectiveOpacity(el) {
    let alpha = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      alpha *= parseFloat(cs(n).opacity);
      if (alpha <= 0.05) return alpha;
    }
    return alpha;
  }

  function isVisible(el) {
    if (!el || SKIP_TAGS.has(el.tagName)) return false;
    const s = cs(el);
    if (s.display === "none" || s.visibility === "hidden" || s.visibility === "collapse") return false;
    const r = rectOf(el);
    if (r.width <= 0 || r.height <= 0) return false;
    if (r.width <= 1 && r.height <= 1 && s.overflow === "hidden") return false;
    return effectiveOpacity(el) > 0.05;
  }

  function ownText(el) {
    let out = "";
    for (const node of el.childNodes) {
      if (node.nodeType === 3) out += node.textContent;
    }
    return out.trim();
  }

  function safeIdent(str) {
    return /^[a-zA-Z_-][a-zA-Z0-9_-]*$/.test(str);
  }

  function uniqueSelector(el) {
    if (!el || el.nodeType !== 1) return "body";
    if (el === document.body) return "body";
    if (el === document.documentElement) return "html";
    if (el.id && safeIdent(el.id)) {
      const sel = "#" + el.id;
      try {
        if (document.querySelector(sel) === el) return sel;
      } catch {}
    }
    const tag = el.tagName.toLowerCase();
    const classes = [...el.classList].filter((c) => safeIdent(c) && c.length <= 32).slice(0, 2);
    if (classes.length) {
      const clsSel = tag + "." + classes.join(".");
      try {
        const list = document.querySelectorAll(clsSel);
        if (list.length === 1 && list[0] === el) return clsSel;
      } catch {}
    }
    const parts = [];
    let cur = el;
    for (let depth = 0; cur && cur.nodeType === 1 && cur !== document.body && depth < 4; depth++) {
      if (cur.id && safeIdent(cur.id)) {
        parts.unshift("#" + cur.id);
        break;
      }
      const cTag = cur.tagName.toLowerCase();
      const cCls = [...cur.classList].filter((c) => safeIdent(c) && c.length <= 28).slice(0, 2);
      let seg = cTag + (cCls.length ? "." + cCls.join(".") : "");
      const parent = cur.parentElement;
      if (parent) {
        const sameTag = [...parent.children].filter((ch) => ch.tagName === cur.tagName);
        if (sameTag.length > 1) {
          const idx = sameTag.indexOf(cur) + 1;
          seg += `:nth-of-type(${idx})`;
        }
      }
      parts.unshift(seg);
      const candidate = parts.join(" > ");
      try {
        const matches = document.querySelectorAll(candidate);
        if (matches.length === 1 && matches[0] === el) return candidate;
      } catch {}
      cur = parent;
    }
    return parts.join(" > ") || tag;
  }

  function sampleSelectors(elements, limit = 3) {
    const out = [];
    const seen = new Set();
    for (const el of elements) {
      const sel = uniqueSelector(el);
      if (!seen.has(sel)) {
        seen.add(sel);
        out.push(sel);
        if (out.length >= limit) break;
      }
    }
    return out;
  }

  function parseRadiusPx(raw, refSize) {
    if (!raw || raw === "0px") return 0;
    const first = raw.split(/\s+/)[0];
    if (first.endsWith("%")) return (parseFloat(first) / 100) * refSize;
    const n = parseFloat(first);
    return Number.isFinite(n) ? n : 0;
  }

  function cornerRadii(el) {
    const s = cs(el);
    const r = rectOf(el);
    const ref = Math.min(r.width, r.height);
    return [
      parseRadiusPx(s.borderTopLeftRadius, ref),
      parseRadiusPx(s.borderTopRightRadius, ref),
      parseRadiusPx(s.borderBottomRightRadius, ref),
      parseRadiusPx(s.borderBottomLeftRadius, ref),
    ];
  }

  function hasVisibleBorder(el) {
    const s = cs(el);
    let sides = 0;
    for (const side of ["Top", "Right", "Bottom", "Left"]) {
      const w = parseFloat(s["border" + side + "Width"]);
      const st = s["border" + side + "Style"];
      const c = toRgba(s["border" + side + "Color"]);
      if (w >= 0.5 && st !== "none" && st !== "hidden" && c.a >= 0.06) sides++;
    }
    return sides >= 2;
  }

  function effectiveBg(el) {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const c = toRgba(cs(n).backgroundColor);
      if (c.a >= 0.08) return c;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }

  function hasDistinctBg(el) {
    const s = cs(el);
    if (s.backgroundImage && s.backgroundImage !== "none") return true;
    const bg = toRgba(s.backgroundColor);
    if (bg.a < 0.06) return false;
    const parentBg = el.parentElement ? effectiveBg(el.parentElement) : { r: 255, g: 255, b: 255, a: 1 };
    return colorDist(bg, parentBg) >= 10 || bg.a < 0.95;
  }

  function splitTopLevel(str, sepChar = ",") {
    const parts = [];
    let depth = 0;
    let start = 0;
    for (let i = 0; i < str.length; i++) {
      const ch = str[i];
      if (ch === "(") depth++;
      else if (ch === ")") depth = Math.max(0, depth - 1);
      else if (ch === sepChar && depth === 0) {
        parts.push(str.slice(start, i).trim());
        start = i + 1;
      }
    }
    const tail = str.slice(start).trim();
    if (tail) parts.push(tail);
    return parts;
  }

  function parseShadows(shadowStr) {
    if (!shadowStr || shadowStr === "none") return [];
    const layers = splitTopLevel(shadowStr, ",");
    const parsed = [];
    for (const layer of layers) {
      const colorMatch = layer.match(/(?:rgba?|hsla?|oklch|oklab|lch|lab|color)\([^)]+\)|#[0-9a-fA-F]{3,8}/i);
      const color = colorMatch ? toRgba(colorMatch[0]) : { r: 0, g: 0, b: 0, a: 1 };
      const withoutColor = colorMatch ? layer.replace(colorMatch[0], " ") : layer;
      const lengths = [...withoutColor.matchAll(/-?\d+(?:\.\d+)?px/gi)].map((m) => parseFloat(m[0]));
      const blur = lengths[2] ?? 0;
      const inset = /\binset\b/i.test(withoutColor);
      parsed.push({ color, hsl: rgbToHsl(color.r, color.g, color.b), blur, inset });
    }
    return parsed;
  }

  function extractGradientColors(bgImage) {
    if (!bgImage || !bgImage.includes("gradient(")) return [];
    const tokens = bgImage.match(/(?:rgba?|hsla?|oklch|oklab|lch|lab|color)\([^)]+\)|#[0-9a-fA-F]{3,8}/gi) || [];
    return tokens.map((tok) => {
      const rgba = toRgba(tok);
      return { rgba, hsl: rgbToHsl(rgba.r, rgba.g, rgba.b) };
    });
  }

  const allVisible = [];
  const rawNodes = [document.body, ...document.body.querySelectorAll("*")];
  for (const el of rawNodes) {
    if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") continue;
    if (isVisible(el)) allVisible.push(el);
  }

  const findings = [];
  const addFinding = (item) => findings.push(item);

  // ---------- 1. 胶囊眉标 & 全大写宽字距小眉标（高） ----------
  const headings = allVisible.filter((el) => /^H[1-3]$/.test(el.tagName));
  const pillEyebrows = [];
  const capsEyebrows = [];
  const matchedEyebrowSet = new Set();

  for (const h of headings) {
    const hr = rectOf(h);
    const candidates = [];
    for (const el of allVisible) {
      if (el === h || el.contains(h) || h.contains(el)) continue;
      if (/^H[1-6]$/.test(el.tagName)) continue;
      if (el.matches("nav,ul,ol,table,form,input,textarea,select,img,svg,section,main,header,footer")) continue;
      if (el.closest("nav")) continue;
      const r = rectOf(el);
      const gap = hr.top - r.bottom;
      if (gap < -6 || gap > 80) continue;
      if (r.height > 46) continue;
      const horizOverlap = Math.min(r.right, hr.right) >= Math.max(r.left, hr.left) - 48;
      if (!horizOverlap) continue;
      const text = (el.innerText || "").trim().replace(/\s+/g, " ");
      const charCount = Array.from(text).length;
      if (charCount < 2 || charCount > 24) continue;
      const s = cs(el);
      const fs = parseFloat(s.fontSize);
      if (!(fs > 0 && fs <= 13.1)) continue;
      candidates.push({ el, r, s, text, fs });
    }

    // 优先判断最内层带样式的元素，避免包装 div 与内部 span 重复命中。
    candidates.sort((a, b) => a.r.width * a.r.height - b.r.width * b.r.height);
    for (const c of candidates) {
      if (matchedEyebrowSet.has(c.el)) continue;
      if ([...matchedEyebrowSet].some((m) => c.el.contains(m) || m.contains(c.el))) continue;
      const radii = cornerRadii(c.el);
      const minR = Math.min(...radii);
      const hasBoxStyle = hasVisibleBorder(c.el) || hasDistinctBg(c.el);
      const isPill = hasBoxStyle && minR >= 8 && (minR >= c.r.height / 2 - 1 || minR >= 999);
      if (isPill) {
        matchedEyebrowSet.add(c.el);
        pillEyebrows.push(c.el);
        continue;
      }
      const ls = parseFloat(c.s.letterSpacing);
      const latinLetters = (c.text.match(/[A-Za-z]/g) || []).length;
      const isUppercase =
        c.s.textTransform === "uppercase" ||
        (latinLetters >= 3 && c.text === c.text.toUpperCase() && c.text !== c.text.toLowerCase());
      if (isUppercase && Number.isFinite(ls) && ls >= 0.8) {
        matchedEyebrowSet.add(c.el);
        capsEyebrows.push(c.el);
      }
    }
  }

  if (pillEyebrows.length) {
    addFinding({
      id: "pill-eyebrow",
      name: "胶囊眉标",
      level: "高",
      count: pillEyebrows.length,
      samples: sampleSelectors(pillEyebrows),
      evidence: `标题上方发现 ${pillEyebrows.length} 个小字胶囊状眉标（字号<=13px 且带胶囊圆角与底色/边框）`,
      advice: "去掉眉标，把有效信息并进主标题或直接删掉",
    });
  }
  if (capsEyebrows.length) {
    addFinding({
      id: "caps-eyebrow",
      name: "全大写宽字距眉标",
      level: "高",
      count: capsEyebrows.length,
      samples: sampleSelectors(capsEyebrows),
      evidence: `标题上方发现 ${capsEyebrows.length} 个全大写加宽字距的小眉标（字号<=13px）`,
      advice: "去掉装饰性眉标，直接让标题承担层级与信息",
    });
  }

  // ---------- 2. 紫蓝渐变首屏 / 高饱和彩色光晕（高） ----------
  const purpleBlueGradEls = [];
  const glowEls = [];
  let totalGradientCount = 0;

  function hasPurpleBlueGradient(bgImg) {
    const colors = extractGradientColors(bgImg);
    return colors.some(({ rgba, hsl }) => rgba.a > 0.1 && hsl.h >= 230 && hsl.h <= 300 && hsl.s > 60 && hsl.l >= 12 && hsl.l <= 92);
  }

  const bgCandidates = [document.documentElement, ...allVisible];
  for (const el of bgCandidates) {
    const s = cs(el);
    const clip = s.backgroundClip || s.webkitBackgroundClip || "";
    const isTextClip = clip === "text";
    let elemHasGrad = false;
    if (s.backgroundImage && s.backgroundImage.includes("gradient(")) {
      elemHasGrad = true;
      totalGradientCount++;
    }
    const r = rectOf(el);
    const inFirstScreen = el === document.documentElement || el === document.body || (r.top < innerHeight && r.bottom > 0);
    if (inFirstScreen && !isTextClip) {
      let hit = false;
      if (elemHasGrad && (el === document.documentElement || el === document.body || (r.width >= 100 && r.height >= 40))) {
        if (hasPurpleBlueGradient(s.backgroundImage)) hit = true;
      }
      if (!hit && el !== document.documentElement) {
        for (const pseudo of ["::before", "::after"]) {
          const ps = getComputedStyle(el, pseudo);
          if (ps.content && ps.content !== "none" && ps.backgroundImage && ps.backgroundImage.includes("gradient(")) {
            totalGradientCount++;
            if (hasPurpleBlueGradient(ps.backgroundImage)) {
              hit = true;
              break;
            }
          }
        }
      }
      if (hit) purpleBlueGradEls.push(el);
    }

    // 检查按钮、标题上的 >=40px 高饱和彩色阴影光晕。
    if (el.matches('button, a, [role="button"], input[type="submit"], input[type="button"], h1, h2, h3')) {
      const shadows = [...parseShadows(s.boxShadow), ...parseShadows(s.textShadow)];
      const hasGlow = shadows.some(
        (sh) => !sh.inset && sh.blur >= 40 && sh.color.a >= 0.12 && sh.hsl.s > 55 && sh.hsl.l >= 12 && sh.hsl.l <= 92
      );
      if (hasGlow) glowEls.push(el);
    }
  }

  const heroGlowSet = new Set([...purpleBlueGradEls, ...glowEls]);
  if (heroGlowSet.size) {
    const parts = [];
    if (purpleBlueGradEls.length) parts.push(`首屏 ${purpleBlueGradEls.length} 处高饱和紫蓝渐变背景`);
    if (glowEls.length) parts.push(`${glowEls.length} 处按钮/标题带 >=40px 高饱和彩色光晕`);
    addFinding({
      id: "purple-blue-hero",
      name: "紫蓝渐变首屏/光晕",
      level: "高",
      count: heroGlowSet.size,
      samples: sampleSelectors([...heroGlowSet]),
      evidence: `检测到${parts.join("，以及")}`,
      advice: "改用克制的纯色底面与低模糊自然投影，去掉紫蓝渐变和霓虹光晕",
    });
  }

  // ---------- 3. 套娃卡片（高） ----------
  const NON_CARD_TAGS = new Set([
    "HTML", "BODY", "BUTTON", "A", "INPUT", "SELECT", "TEXTAREA",
    "IMG", "SVG", "SPAN", "P", "H1", "H2", "H3", "H4", "H5", "H6",
    "SMALL", "STRONG", "EM", "LABEL", "CODE", "PRE", "TABLE", "TR", "TD", "TH",
  ]);
  const cardEls = [];
  const cardSet = new Set();

  for (const el of allVisible) {
    if (NON_CARD_TAGS.has(el.tagName)) continue;
    const r = rectOf(el);
    if (r.width < 80 || r.height < 40) continue;
    const radii = cornerRadii(el);
    if (Math.min(...radii) < 4) continue;
    const s = cs(el);
    const hasShadow = parseShadows(s.boxShadow).some((sh) => sh.color.a >= 0.05);
    if (hasVisibleBorder(el) || hasShadow || hasDistinctBg(el)) {
      cardEls.push(el);
      cardSet.add(el);
    }
  }

  const nestedCards = [];
  let maxCardDepth = 0;
  for (const el of cardEls) {
    let depth = 1;
    for (let p = el.parentElement; p; p = p.parentElement) {
      if (cardSet.has(p)) depth++;
    }
    if (depth > maxCardDepth) maxCardDepth = depth;
    if (depth >= 3) nestedCards.push(el);
  }

  if (nestedCards.length) {
    addFinding({
      id: "nested-cards",
      name: "套娃卡片",
      level: "高",
      count: nestedCards.length,
      samples: sampleSelectors(nestedCards),
      evidence: `圆角容器层层嵌套达到 ${maxCardDepth} 层（共 ${nestedCards.length} 处 >=3 层）`,
      advice: "拆掉内层包裹边框和底色，用留白、字号对比和细分割线分块",
    });
  }

  // ---------- 4. Emoji 当图标（高） ----------
  const EMOJI_RE = /\p{Extended_Pictographic}/u;
  const emojiEls = [];
  const emojiSet = new Set();

  for (const el of allVisible) {
    const raw = ownText(el).replace(/[\u00A9\u00AE\u2122]/g, "");
    if (!raw || !EMOJI_RE.test(raw)) continue;
    const inTargetSlot = Boolean(el.closest('button, [role="button"], nav, [role="navigation"], h1, h2, h3, h4, a'));
    const stripped = raw.replace(/\s+/g, "");
    const pureEmojiSlot = Array.from(stripped).length <= 4 && !/[A-Za-z0-9\u4e00-\u9fff]/.test(stripped);
    if (inTargetSlot || pureEmojiSlot) {
      if (!emojiSet.has(el)) {
        emojiSet.add(el);
        emojiEls.push(el);
      }
    }
  }

  if (emojiEls.length) {
    addFinding({
      id: "emoji-icon",
      name: "Emoji 当图标",
      level: "高",
      count: emojiEls.length,
      samples: sampleSelectors(emojiEls),
      evidence: `按钮、导航、标题或图标位中有 ${emojiEls.length} 处直接使用 emoji 充当图标`,
      advice: "删掉装饰性 emoji，必需图标改用风格统一的简洁 SVG",
    });
  }

  // ---------- 5. 假指标（高） ----------
  const METRIC_RE = /(?:\b\d{1,3}(?:,\d{3})+\+?|\b\d+(?:\.\d+)?[kKmMbB]\+?|\b\d{2,3}(?:\.\d+)?%|\b\d+(?:\.\d+)?[xX×]\b|\b\d{2,}\+|\d+(?:\.\d+)?[万亿]\+?)/g;
  const METRIC_CTX_RE = /(?:用户|客户|企业|团队|信任|信赖|满意|好评|可用|在线|提升|增长|加速|节省|全球|开发者|创作者|活跃|\b(?:users?|customers?|clients?|teams?|companies|trusted|trust|rated|rating|happy|satisfied|satisfaction|uptime|faster|growth|active|developers?|creators?|worldwide|reviews?|stars?)\b)/i;

  const metricHitEls = [];
  const metricTokens = [];

  for (const el of allVisible) {
    const r = rectOf(el);
    if (r.top >= innerHeight || r.bottom <= 0) continue;
    const text = ownText(el);
    if (!text) continue;
    const nums = text.match(METRIC_RE);
    if (!nums) continue;

    // 向上最多查两层父容器找相邻上下文词，避免整页大容器误算。
    let host = null;
    for (let node = el, step = 0; node && step < 3; node = node.parentElement, step++) {
      const ctxText = (node.innerText || "").trim().replace(/\s+/g, " ");
      if (ctxText.length > 260) break;
      if (METRIC_CTX_RE.test(ctxText)) {
        host = node;
        break;
      }
    }
    if (!host) continue;
    if (metricHitEls.some((m) => m === host || m.contains(host) || host.contains(m))) continue;
    metricHitEls.push(host);
    metricTokens.push(nums[0]);
  }

  if (metricHitEls.length) {
    const preview = [...new Set(metricTokens)].slice(0, 4).join("、");
    addFinding({
      id: "fake-metrics",
      name: "疑似假指标",
      level: "高",
      count: metricHitEls.length,
      samples: sampleSelectors(metricHitEls),
      evidence: `首屏出现 ${metricHitEls.length} 处宣传型数据（${preview}），需核对是否真实`,
      advice: "逐项核对数字是否有真实出处；没有则删掉，改用具体产品能力或实景",
    });
  }

  // ---------- 6. 通用首屏组合 & 紧跟三栏等宽卡片（高 / 单出三卡为低） ----------
  const heroHeadings = allVisible
    .filter((el) => /^H[12]$/.test(el.tagName) && rectOf(el).top < innerHeight && parseFloat(cs(el).fontSize) >= 28)
    .sort((a, b) => parseFloat(cs(b).fontSize) - parseFloat(cs(a).fontSize));

  let genericHeroHit = null;
  let heroBottom = innerHeight * 0.65;

  function classifyButton(el) {
    const s = cs(el);
    const bg = toRgba(s.backgroundColor);
    const hasGrad = s.backgroundImage && s.backgroundImage.includes("gradient(");
    const parentBg = el.parentElement ? effectiveBg(el.parentElement) : { r: 255, g: 255, b: 255, a: 1 };
    const isSolid = hasGrad || (bg.a >= 0.65 && colorDist(bg, parentBg) >= 15);
    const isOutline = !isSolid && hasVisibleBorder(el);
    return { isSolid, isOutline };
  }

  if (heroHeadings.length) {
    const h1 = heroHeadings[0];
    const hr = rectOf(h1);
    const hs = cs(h1);
    const parentAlign = h1.parentElement ? cs(h1.parentElement).textAlign : "";
    const isCentered = hs.textAlign === "center" || hs.textAlign === "-webkit-center" || parentAlign === "center";

    // 找到包含 h1 的首屏区块，便于定位下方 CTA 与紧跟的三卡区块。
    let heroSection = h1.closest("section, header, main > div") || h1.parentElement;
    if (heroSection && rectOf(heroSection).height > innerHeight * 1.4) heroSection = h1.parentElement;
    if (heroSection) heroBottom = Math.min(rectOf(heroSection).bottom, innerHeight * 1.25);

    if (isCentered) {
      const ctaContainers = allVisible.filter((el) => {
        if (el === document.body) return false;
        const r = rectOf(el);
        if (r.top < hr.bottom - 10 || r.top > hr.bottom + 360) return false;
        const btns = [...el.children].filter(
          (ch) => isVisible(ch) && ch.matches('button, a, [role="button"], input[type="button"], input[type="submit"]')
        );
        if (btns.length !== 2) return false;
        const r1 = rectOf(btns[0]);
        const r2 = rectOf(btns[1]);
        if (r1.height < 26 || r2.height < 26 || r1.width < 56 || r2.width < 56) return false;
        const cy1 = r1.top + r1.height / 2;
        const cy2 = r2.top + r2.height / 2;
        const sideBySide = Math.abs(cy1 - cy2) <= 22 && (r1.right <= r2.left + 12 || r2.right <= r1.left + 12);
        if (!sideBySide) return false;
        const c1 = classifyButton(btns[0]);
        const c2 = classifyButton(btns[1]);
        return (c1.isSolid && c2.isOutline) || (c2.isSolid && c1.isOutline);
      });

      if (ctaContainers.length) {
        genericHeroHit = { h1, cta: ctaContainers[0] };
        heroBottom = Math.max(heroBottom, rectOf(ctaContainers[0]).bottom);
      }
    }
  }

  if (genericHeroHit) {
    addFinding({
      id: "generic-hero-cta",
      name: "通用首屏组合",
      level: "高",
      count: 1,
      samples: sampleSelectors([genericHeroHit.h1, genericHeroHit.cta]),
      evidence: "首屏为居中大标题配一实一描两个并排按钮的经典模板组合",
      advice: "打破居中堆叠，首屏直接展示真实产品界面、内容或核心操作本身",
    });
  }

  // 检测首屏后紧跟的“三个等宽卡片（图标+标题+一段话）”。
  function looksLikeIconTitleDescCard(el) {
    const r = rectOf(el);
    if (r.width < 150 || r.height < 90) return false;
    const hasHeading = Boolean(el.querySelector("h2, h3, h4, h5, strong, [class*='title']"));
    const descEl = [...el.querySelectorAll("p, div, span")].find((n) => {
      if (n.closest("h2,h3,h4,h5")) return false;
      const t = (n.innerText || "").trim();
      return t.length >= 12 && !n.querySelector("h2,h3,h4,h5");
    });
    if (!hasHeading || !descEl) return false;
    const hasSvgOrImg = [...el.querySelectorAll("svg, img")].some((ic) => {
      const ir = rectOf(ic);
      return ir.width >= 12 && ir.width <= 72 && ir.height >= 12 && ir.height <= 72;
    });
    const hasEmojiOrIconBox = [...el.querySelectorAll("*")].some((ic) => {
      const ir = rectOf(ic);
      if (ir.width < 14 || ir.width > 72 || ir.height < 14 || ir.height > 72) return false;
      const t = ownText(ic).replace(/[\u00A9\u00AE\u2122]/g, "");
      return EMOJI_RE.test(t) || /icon/i.test(String(ic.className || ""));
    });
    return hasSvgOrImg || hasEmojiOrIconBox;
  }

  let threeCardRow = null;
  for (const el of allVisible) {
    if (el === document.body) continue;
    const r = rectOf(el);
    if (r.top < heroBottom - 100 || r.top > heroBottom + 650) continue;
    const children = [...el.children].filter((ch) => isVisible(ch));
    if (children.length !== 3) continue;
    const widths = children.map((ch) => rectOf(ch).width);
    const tops = children.map((ch) => rectOf(ch).top);
    const maxW = Math.max(...widths);
    const minW = Math.min(...widths);
    const equalWidth = maxW > 0 && (maxW - minW) / maxW <= 0.12;
    const sameRow = Math.max(...tops) - Math.min(...tops) <= 24;
    // 移动端三栏可能折成纵向等宽堆叠，也视为同一组三卡布局。
    const mobileStack = innerWidth < 600 && (cs(el).display === "grid" || cs(el).display === "flex");
    if (!equalWidth || (!sameRow && !mobileStack)) continue;
    if (children.every(looksLikeIconTitleDescCard)) {
      threeCardRow = { container: el, cards: children };
      break;
    }
  }

  if (threeCardRow) {
    const paired = Boolean(genericHeroHit);
    addFinding({
      id: "generic-three-cards",
      name: paired ? "通用三卡卖点墙" : "独立三卡卖点墙",
      level: paired ? "高" : "低",
      count: 3,
      samples: sampleSelectors([threeCardRow.container, ...threeCardRow.cards], 3),
      evidence: paired
        ? "通用首屏下方紧跟 3 张等宽的「图标+标题+一段话」卡片，模板骨架明显"
        : "首屏下方出现 3 张等宽的「图标+标题+一段话」卡片（未与居中双按钮首屏叠加）",
      advice: "改掉均分三栏卖点卡片，按信息主次做不对称排版或用真实内容代替",
    });
  }

  // ---------- 7. 万物皆圆角（中） ----------
  const FULL_BLEED_TAGS = new Set(["HEADER", "FOOTER", "NAV", "MAIN", "SECTION", "BODY", "HTML"]);
  const styledBoxes = [];
  const radiusBucketCounts = new Map();
  const distinctNonZeroRadii = new Set();

  for (const el of allVisible) {
    if (el === document.body || el.tagName === "SVG" || el.tagName === "IMG") continue;
    const s = cs(el);
    if (s.display === "inline") continue;
    const r = rectOf(el);
    if (r.width < 20 || r.height < 20) continue;
    const hasVisualBox = hasVisibleBorder(el) || hasDistinctBg(el);
    if (!hasVisualBox) continue;
    const radii = cornerRadii(el);
    const avgR = Math.round((radii[0] + radii[1] + radii[2] + radii[3]) / 4);
    if (avgR > 0) distinctNonZeroRadii.add(avgR >= 999 ? 9999 : avgR);
    // 排除满屏通栏的直角背景带，只统计页面里的独立盒子。
    if (FULL_BLEED_TAGS.has(el.tagName) && r.width >= innerWidth - 4 && avgR === 0 && !hasVisibleBorder(el)) continue;
    styledBoxes.push({ el, radius: avgR >= 999 ? 9999 : avgR });
  }

  if (styledBoxes.length >= 6) {
    // 相差不超过 1px 合并统计同一圆角。
    const sorted = [...styledBoxes].sort((a, b) => a.radius - b.radius);
    const groups = [];
    for (const item of sorted) {
      const last = groups.at(-1);
      if (last && Math.abs(item.radius - last.radius) <= 1) {
        last.items.push(item.el);
      } else {
        groups.push({ radius: item.radius, items: [item.el] });
      }
    }
    groups.sort((a, b) => b.items.length - a.items.length);
    const top = groups[0];
    const ratio = top ? top.items.length / styledBoxes.length : 0;
    if (top && top.radius >= 16 && ratio >= 0.8) {
      addFinding({
        id: "everything-rounded",
        name: "万物皆圆角",
        level: "中",
        count: top.items.length,
        samples: sampleSelectors(top.items),
        evidence: `${styledBoxes.length} 个带底色/边框盒子中有 ${top.items.length} 个（${Math.round(ratio * 100)}%）共用约 ${top.radius}px 大圆角`,
        advice: "按元素层级拉开圆角大小（容器、控件、标签区分开），或整体收小圆角",
      });
    }
  }

  // ---------- 8. 渐变文字标题（中） ----------
  const gradHeadings = [];
  for (const el of allVisible) {
    if (!el.matches("h1, h1 *")) continue;
    const s = cs(el);
    const clip = s.backgroundClip || s.webkitBackgroundClip || "";
    if (clip === "text" && s.backgroundImage && s.backgroundImage.includes("gradient(")) {
      const target = el.closest("h1") || el;
      if (!gradHeadings.includes(target)) gradHeadings.push(target);
    }
  }

  if (gradHeadings.length) {
    addFinding({
      id: "gradient-text-heading",
      name: "渐变文字标题",
      level: "中",
      count: gradHeadings.length,
      samples: sampleSelectors(gradHeadings),
      evidence: `${gradHeadings.length} 个 h1 标题使用了 background-clip: text 渐变字效`,
      advice: "改回高对比纯色标题，靠字号、字重和版式节奏建立主次",
    });
  }

  // ---------- 9. 玻璃拟态滥用（中 / 3-4 个为低） ----------
  const glassEls = [];
  for (const el of allVisible) {
    const s = cs(el);
    const bf = s.backdropFilter || s.webkitBackdropFilter || "";
    if (/blur\(\s*(?!0(?:px)?\s*\))/i.test(bf)) glassEls.push(el);
  }

  if (glassEls.length >= 5) {
    addFinding({
      id: "glassmorphism-overuse",
      name: "玻璃拟态滥用",
      level: "中",
      count: glassEls.length,
      samples: sampleSelectors(glassEls),
      evidence: `全页有 ${glassEls.length} 个元素使用 backdrop-filter 模糊玻璃效果`,
      advice: "删掉卡片和常规块上的毛玻璃，仅在极少数浮层/顶栏按需保留",
    });
  } else if (glassEls.length >= 3) {
    addFinding({
      id: "small-glass-cluster",
      name: "局部玻璃拟态",
      level: "低",
      count: glassEls.length,
      samples: sampleSelectors(glassEls),
      evidence: `页面有 ${glassEls.length} 个元素使用 backdrop-filter 模糊效果，接近滥用临界`,
      advice: "确认这些毛玻璃是否真正遮挡动态内容，否则改用不透明底面",
    });
  }

  // ---------- 10. 整页同一种入场（中 / 4-7 个为低） ----------
  const fadeUpKeyframes = new Set();
  for (const sheet of document.styleSheets) {
    let rules;
    try {
      rules = sheet.cssRules;
    } catch {
      continue;
    }
    for (const rule of rules || []) {
      if (rule.type !== CSSRule.KEYFRAMES_RULE) continue;
      for (const kf of rule.cssRules || []) {
        const keyText = (kf.keyText || "").toLowerCase();
        if (!/(?:^|,)\s*(?:0%|from)\s*(?:,|$)/.test(keyText)) continue;
        const op = parseFloat(kf.style.opacity);
        const tf = kf.style.transform || "";
        const hasTranslateY = /translateY\(|translate3d\([^,]+,\s*(?!0(?:px)?\s*,)|translate\([^,]+,\s*(?!0(?:px)?\s*\))/i.test(tf);
        if (Number.isFinite(op) && op <= 0.2 && hasTranslateY) {
          fadeUpKeyframes.add(rule.name);
        }
      }
    }
  }

  const animGroups = new Map();
  const fadeUpEls = [];
  let animatedElements = 0;

  for (const el of allVisible) {
    const rawNames = cs(el).animationName;
    if (!rawNames || rawNames === "none") continue;
    const names = rawNames.split(",").map((n) => n.trim()).filter((n) => n && n !== "none");
    if (!names.length) continue;
    animatedElements++;
    for (const name of names) {
      if (!animGroups.has(name)) animGroups.set(name, []);
      animGroups.get(name).push(el);
    }
    if (names.some((n) => fadeUpKeyframes.has(n))) fadeUpEls.push(el);
  }

  let topAnimName = "";
  let topAnimEls = [];
  for (const [name, list] of animGroups) {
    if (list.length > topAnimEls.length) {
      topAnimName = name;
      topAnimEls = list;
    }
  }

  if (topAnimEls.length >= 8 || fadeUpEls.length >= 8) {
    const useFadeUp = fadeUpEls.length >= topAnimEls.length && fadeUpEls.length >= 8;
    const hitEls = useFadeUp ? fadeUpEls : topAnimEls;
    const desc = useFadeUp
      ? `${fadeUpEls.length} 个元素共用 opacity:0 + translateY 入场关键帧（${[...fadeUpKeyframes].slice(0, 3).join("、")}）`
      : `${topAnimEls.length} 个元素共用同一个 animation-name「${topAnimName}」`;
    addFinding({
      id: "uniform-entry-animation",
      name: "整页同一种入场",
      level: "中",
      count: hitEls.length,
      samples: sampleSelectors(hitEls),
      evidence: desc,
      advice: "删掉批量元素上的统一渐显上浮入场，只为真正需要引导注意力的状态变化保留动效",
    });
  } else if (topAnimEls.length >= 4) {
    addFinding({
      id: "small-uniform-entry",
      name: "局部同类入场动画",
      level: "低",
      count: topAnimEls.length,
      samples: sampleSelectors(topAnimEls),
      evidence: `${topAnimEls.length} 个元素共用同一个 animation-name「${topAnimName}」`,
      advice: "确认这些入场动画是否多余，静态内容块可直接呈现",
    });
  }

  // ---------- 11. 左侧彩条（中 / 1-2 个为低） ----------
  const leftBarEls = [];
  for (const el of allVisible) {
    const s = cs(el);
    const blw = parseFloat(s.borderLeftWidth);
    if (!(blw >= 3) || s.borderLeftStyle === "none" || s.borderLeftStyle === "hidden") continue;
    const btw = parseFloat(s.borderTopWidth);
    const brw = parseFloat(s.borderRightWidth);
    const bbw = parseFloat(s.borderBottomWidth);
    // 排除四边等宽边框，只命中强调性的左侧竖条。
    const isLeftEmphasized = btw < blw || brw < blw || bbw < blw || s.borderTopStyle === "none";
    if (!isLeftEmphasized) continue;
    const c = toRgba(s.borderLeftColor);
    const hsl = rgbToHsl(c.r, c.g, c.b);
    if (c.a >= 0.2 && hsl.s >= 25 && hsl.l >= 12 && hsl.l <= 88) {
      leftBarEls.push(el);
    }
  }

  if (leftBarEls.length >= 3) {
    addFinding({
      id: "left-accent-bar",
      name: "左侧彩条",
      level: "中",
      count: leftBarEls.length,
      samples: sampleSelectors(leftBarEls),
      evidence: `发现 ${leftBarEls.length} 个元素带有 >=3px 的有彩度左侧强调边条`,
      advice: "去掉批量左侧彩条，用标题层级、留白或单处低饱和分隔线区分块",
    });
  } else if (leftBarEls.length >= 1) {
    addFinding({
      id: "isolated-left-accent-bar",
      name: "零星左侧彩条",
      level: "低",
      count: leftBarEls.length,
      samples: sampleSelectors(leftBarEls),
      evidence: `发现 ${leftBarEls.length} 处 >=3px 的彩色左侧边条`,
      advice: "若非必要引用/状态提示，可直接去掉左侧彩条",
    });
  }

  // ---------- 12. 弱信号：按钮多层彩色阴影（低） ----------
  const multiColorShadowBtns = [];
  for (const el of allVisible) {
    if (!el.matches('button, a, [role="button"], input[type="button"], input[type="submit"]')) continue;
    const coloredLayers = parseShadows(cs(el).boxShadow).filter(
      (sh) => !sh.inset && sh.color.a >= 0.1 && sh.hsl.s >= 25 && sh.hsl.l >= 12 && sh.hsl.l <= 92
    );
    if (coloredLayers.length >= 3) multiColorShadowBtns.push(el);
  }

  if (multiColorShadowBtns.length) {
    addFinding({
      id: "multi-colored-shadow-btn",
      name: "按钮多层彩色阴影",
      level: "低",
      count: multiColorShadowBtns.length,
      samples: sampleSelectors(multiColorShadowBtns),
      evidence: `${multiColorShadowBtns.length} 个按钮叠加了 3 层及以上彩色阴影`,
      advice: "把按钮阴影收束到最多 1 层中性弱投影，或直接去掉阴影",
    });
  }

  const levelOrder = { 高: 0, 中: 1, 低: 2 };
  findings.sort((a, b) => levelOrder[a.level] - levelOrder[b.level] || b.count - a.count);

  return {
    findings,
    stats: {
      visibleElements: allVisible.length,
      cards: cardEls.length,
      gradients: totalGradientCount,
      radiusVariants: distinctNonZeroRadii.size,
      backdropBlurCount: glassEls.length,
      animatedElements,
    },
  };
}

// ---------- 终端中文表格与后续命令格式化 ----------
function displayWidth(str) {
  let w = 0;
  for (const ch of String(str)) {
    const code = ch.codePointAt(0);
    // 东亚宽字符按 2 列宽计，保证表格大致对齐。
    w +=
      (code >= 0x1100 &&
        (code <= 0x115f ||
          code === 0x2329 ||
          code === 0x232a ||
          (code >= 0x2e80 && code <= 0xa4cf && code !== 0x303f) ||
          (code >= 0xac00 && code <= 0xd7a3) ||
          (code >= 0xf900 && code <= 0xfaff) ||
          (code >= 0xfe10 && code <= 0xfe19) ||
          (code >= 0xfe30 && code <= 0xfe6f) ||
          (code >= 0xff00 && code <= 0xff60) ||
          (code >= 0xffe0 && code <= 0xffe6) ||
          (code >= 0x20000 && code <= 0x3fffd)))
        ? 2
        : 1;
  }
  return w;
}

function padEndDisplay(str, width) {
  const s = String(str);
  const diff = width - displayWidth(s);
  return diff > 0 ? s + " ".repeat(diff) : s;
}

function renderTable(headers, rows) {
  const widths = headers.map((h, i) => Math.max(displayWidth(h), ...rows.map((r) => displayWidth(r[i] ?? ""))));
  const sep = widths.map((w) => "-".repeat(w)).join("-+-");
  const formatRow = (row) => row.map((cell, i) => padEndDisplay(cell ?? "", widths[i])).join(" | ");
  return [formatRow(headers), sep, ...rows.map(formatRow)].join("\n");
}

function quoteShellPath(val) {
  const s = String(val);
  if (/^[A-Za-z0-9_./:@-]+$/.test(s)) return s;
  return "'" + s.replaceAll("'", "'\\''") + "'";
}

function escapeDoubleQuoted(val) {
  return String(val).replace(/([\\"$`])/g, "\\$1");
}

function buildShootCommand(page, findings, outDir, sizeName = "desktop") {
  const picked = [];
  const seen = new Set();
  const ordered = [
    ...findings.filter((f) => f.level === "高"),
    ...findings.filter((f) => f.level === "中"),
  ];
  // 轮询取每条高/中级线索的代表元素，避免同一条线索占满全部标注编号。
  for (let round = 0; round < 3 && picked.length < 6; round++) {
    for (const f of ordered) {
      const sel = (f.samples || [])[round];
      if (!sel || sel === "html" || sel === "body" || seen.has(sel)) continue;
      seen.add(sel);
      picked.push(sel);
      if (picked.length >= 6) break;
    }
  }
  if (!picked.length) return null;
  const shootPath = join(getUpstreamDir(), "scripts", "shoot.mjs");
  const markArg = picked.map((sel, i) => `${i + 1}=${sel}`).join(";");
  const outArg = outDir || "shots";
  return `node ${quoteShellPath(shootPath)} ${quoteShellPath(page)} --size ${sizeName} --mark "${escapeDoubleQuoted(markArg)}" --out ${quoteShellPath(outArg)}`;
}

function printHumanReport(results, outDir) {
  console.log("提示：以下检出项均为模板化线索而非定论，请结合截图人工确认。\n");

  const byPage = new Map();
  for (const entry of results) {
    if (!byPage.has(entry.page)) byPage.set(entry.page, []);
    byPage.get(entry.page).push(entry);
  }

  for (const [page, entries] of byPage) {
    for (const entry of entries) {
      const { size, findings, stats } = entry;
      console.log(`=== ${page} (${size}) ===`);
      console.log(
        `统计：可见元素 ${stats.visibleElements} | 卡片/圆角容器 ${stats.cards} | 渐变 ${stats.gradients} | 非零圆角种类 ${stats.radiusVariants} | 毛玻璃 ${stats.backdropBlurCount} | 入场动画元素 ${stats.animatedElements}`
      );
      if (findings.length) {
        const rows = findings.map((f) => [
          f.level,
          f.name,
          String(f.count),
          (f.samples || []).slice(0, 3).join(", ") || "-",
          f.advice,
        ]);
        console.log(renderTable(["级别", "线索", "数量", "示例选择器", "怎么改"], rows));
      } else {
        console.log("未检出明显的模板化线索。");
      }

      const highCount = findings.filter((f) => f.level === "高").length;
      const verdict =
        highCount >= 2
          ? "一眼像模板：先改首屏骨架，不要逐条修补"
          : "未见明显的模板相，以截图为准";
      console.log(`结论：${verdict}\n`);
    }

    const desktopEntry = entries.find((e) => e.size.startsWith("desktop")) || entries[0];
    const sizeName = desktopEntry.size.split(" ")[0];
    const cmd = buildShootCommand(page, desktopEntry.findings, outDir, sizeName);
    if (cmd) {
      console.log(`标注复核命令：\n  ${cmd}\n`);
    }
  }
}

// ---------- 主流程 ----------
async function main() {
  const { pages, sizes, json, outDir, wait } = parseArgs(process.argv.slice(2));
  const sharedRoot = computeSharedRoot(pages);
  const results = [];

  let session = null;
  try {
    for (const page of pages) {
      for (const sz of sizes) {
        const sizeLabel = sz.name === `${sz.width}x${sz.height}` ? sz.name : `${sz.name} ${sz.width}x${sz.height}`;
        if (!session) {
          session = await openPage({ target: page, width: sz.width, height: sz.height, root: sharedRoot, wait });
        } else {
          await session.navigate({ target: page, width: sz.width, height: sz.height, root: sharedRoot, wait });
        }
        const inspected = await session.evaluate(`(${inspectPageInBrowser.toString()})()`);
        results.push({
          page,
          size: sizeLabel,
          findings: inspected.findings,
          stats: inspected.stats,
        });
      }
    }
  } finally {
    if (session) await session.close();
  }

  if (outDir) {
    const absOut = resolve(outDir);
    mkdirSync(absOut, { recursive: true });
    writeFileSync(join(absOut, "slop.json"), JSON.stringify(results, null, 2) + "\n", "utf8");
  }

  if (json) {
    console.log(JSON.stringify(results, null, 2));
  } else {
    printHumanReport(results, outDir);
    if (outDir) console.log(`JSON 已写入：${join(resolve(outDir), "slop.json")}`);
  }
}

main().catch((error) => {
  fail(error instanceof Error ? error.message : String(error));
});

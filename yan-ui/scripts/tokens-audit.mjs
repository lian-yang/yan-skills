#!/usr/bin/env node
// 设计令牌审计脚本：采集页面计算样式、合并近似值、检查超标与跨页漂移，并可选生成 DESIGN.md 草稿。
import { mkdirSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { computeSharedRoot, openPage } from "./browser.mjs";

const HELP = `令牌审计（tokens-audit）：统计页面的字体、字号、字重、行高、颜色、圆角与阴影，检查离散超标、孤儿值、跨页漂移，并可生成 DESIGN.md 草稿。

用法：
  node scripts/tokens-audit.mjs <页面...> [选项]

示例：
  node scripts/tokens-audit.mjs index.html
  node scripts/tokens-audit.mjs p1.html p2.html p3.html --markdown --out ./audit
  node scripts/tokens-audit.mjs http://127.0.0.1:3000 --size desktop --json

选项：
  --size <尺寸>       检查视口尺寸，默认 desktop (1440x900)
                      支持 desktop、mobile/phone (390x844) 或 宽x高（如 1280x800）
  --json              以 JSON 格式输出结果到标准输出
  --out <目录>        将 JSON 写入 <目录>/tokens.json；配合 --markdown 同时写入 <目录>/tokens.md
  --markdown          额外输出可直接放入 DESIGN.md 的 Markdown 令牌草稿
  --wait <毫秒>       页面加载和字体就绪后的额外等待毫秒数，默认 600
  --help, -h          显示本帮助信息

返回码：
  0  审计顺利完成（有超标或漂移也返回 0）
  1  参数错误、找不到文件/上游模块或浏览器启动失败`;

const LIMITS = [
  { key: "fontSizes", label: "字号种类", threshold: 7 },
  { key: "fontWeights", label: "字重种类", threshold: 4 },
  { key: "textColors", label: "文字颜色种类", threshold: 8 },
  { key: "bgColors", label: "背景颜色种类", threshold: 10 },
  { key: "radii", label: "圆角种类", threshold: 6 },
  { key: "shadows", label: "阴影种类", threshold: 6 },
];

function fail(message) {
  console.error(`tokens-audit 错误：${message}`);
  process.exit(1);
}

function parseSingleSize(raw) {
  const presets = {
    desktop: { name: "desktop", width: 1440, height: 900 },
    mobile: { name: "mobile", width: 390, height: 844 },
    phone: { name: "mobile", width: 390, height: 844 },
  };
  const key = raw.trim().toLowerCase();
  if (presets[key]) return presets[key];
  const m = key.match(/^(\d+)x(\d+)$/);
  if (!m || Number(m[1]) < 1 || Number(m[2]) < 1) {
    fail(`无法识别的视口尺寸「${raw}」；请使用 desktop、mobile 或 宽x高（例如 --size desktop）。`);
  }
  return { name: `${m[1]}x${m[2]}`, width: Number(m[1]), height: Number(m[2]) };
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
  let sizeRaw = "desktop";
  let json = false;
  let markdown = false;
  let outDir = null;
  let wait = 600;

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "--json") {
      json = true;
    } else if (arg === "--markdown") {
      markdown = true;
    } else if (arg === "--size" || arg.startsWith("--size=")) {
      const val = arg.includes("=") ? arg.slice(arg.indexOf("=") + 1) : argv[++i];
      if (!val || val.startsWith("--")) fail("--size 需要一个尺寸值，例如 --size desktop。");
      sizeRaw = val;
    } else if (arg === "--out" || arg.startsWith("--out=")) {
      const val = arg.includes("=") ? arg.slice(arg.indexOf("=") + 1) : argv[++i];
      if (!val || val.startsWith("--")) fail("--out 需要一个输出目录，例如 --out ./audit。");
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

  if (!pages.length) fail("缺少要审计的页面路径或 URL；例如 node scripts/tokens-audit.mjs index.html。");
  return { pages, size: parseSingleSize(sizeRaw), json, markdown, outDir, wait };
}

// ---------- 在页面内一次性采集并聚合 computed style（严禁引用外部变量） ----------
function collectTokensInBrowser() {
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "HEAD", "META", "LINK", "TITLE", "BR", "WBR"]);
  const NON_TEXT_INPUTS = new Set(["hidden", "checkbox", "radio", "range", "color", "file", "image"]);
  const RGB_RE = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+)(%?))?\s*\)$/i;

  function parseRgb(str) {
    if (!str) return null;
    const m = str.trim().match(RGB_RE);
    if (!m) return null;
    const r = Math.round(Number(m[1]));
    const g = Math.round(Number(m[2]));
    const b = Math.round(Number(m[3]));
    let a = 1;
    if (m[4] !== undefined) a = m[5] ? Number(m[4]) / 100 : Number(m[4]);
    if (![r, g, b, a].every(Number.isFinite)) return null;
    a = Math.round(Math.max(0, Math.min(1, a)) * 1000) / 1000;
    return { r, g, b, a };
  }

  function normRgbKey(c) {
    return c.a >= 0.999 ? `rgb(${c.r}, ${c.g}, ${c.b})` : `rgba(${c.r}, ${c.g}, ${c.b}, ${c.a})`;
  }

  const styleCache = new WeakMap();
  const cs = (el) => {
    let s = styleCache.get(el);
    if (!s) {
      s = getComputedStyle(el);
      styleCache.set(el, s);
    }
    return s;
  };

  function effectiveOpacity(el) {
    let a = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      a *= parseFloat(cs(n).opacity);
      if (a <= 0.05) return a;
    }
    return a;
  }

  function isVisible(el) {
    if (!el || SKIP_TAGS.has(el.tagName)) return false;
    const s = cs(el);
    if (s.display === "none" || s.visibility === "hidden" || s.visibility === "collapse") return false;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    if (r.width <= 1 && r.height <= 1 && s.overflow === "hidden") return false;
    return effectiveOpacity(el) > 0.05;
  }

  function hasDirectText(el) {
    for (const node of el.childNodes) {
      if (node.nodeType === 3 && node.textContent.trim().length > 0) return true;
    }
    if (el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
    if (el.tagName === "INPUT" && !NON_TEXT_INPUTS.has((el.type || "text").toLowerCase())) return true;
    return false;
  }

  function parseCornerPx(raw, refSize) {
    if (!raw || raw === "0px") return 0;
    const first = raw.split(/\s+/)[0];
    if (first.endsWith("%")) return (parseFloat(first) / 100) * refSize;
    const n = parseFloat(first);
    return Number.isFinite(n) ? n : 0;
  }

  function inc(map, key) {
    map.set(key, (map.get(key) || 0) + 1);
  }

  const fontFamilies = new Map();
  const fontSizes = new Map();
  const fontWeights = new Map();
  const lineHeightRatios = new Map();
  const textColors = new Map();
  const bgColors = new Map();
  const radii = new Map();
  const shadows = new Map();

  let visibleElements = 0;
  let textElements = 0;

  // 若 html 根节点自身设置了不透明背景色，先计入背景色。
  const htmlBg = parseRgb(cs(document.documentElement).backgroundColor);
  if (htmlBg && htmlBg.a > 0) inc(bgColors, normRgbKey(htmlBg));

  const nodes = [document.body, ...document.body.querySelectorAll("*")];
  for (const el of nodes) {
    if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") continue;
    if (!isVisible(el)) continue;
    visibleElements++;

    const s = cs(el);
    const rect = el.getBoundingClientRect();

    // 背景色（仅统计可解析的 rgb/rgba 且非完全透明）
    const bg = parseRgb(s.backgroundColor);
    if (bg && bg.a > 0) inc(bgColors, normRgbKey(bg));

    // 圆角（排除 0px，百分比按短边折算为 px）
    const ref = Math.min(rect.width, rect.height);
    const corners = [
      parseCornerPx(s.borderTopLeftRadius, ref),
      parseCornerPx(s.borderTopRightRadius, ref),
      parseCornerPx(s.borderBottomRightRadius, ref),
      parseCornerPx(s.borderBottomLeftRadius, ref),
    ];
    const maxR = Math.max(...corners);
    if (maxR > 0.1) {
      const normalized = maxR >= 999 ? 9999 : Math.round(maxR * 10) / 10;
      inc(radii, String(normalized));
    }

    // 阴影（原字符串去重计数）
    if (s.boxShadow && s.boxShadow !== "none") {
      inc(shadows, s.boxShadow.trim());
    }

    // 排版类令牌只从实际承载文字的元素采集，避免空布局容器稀释比例。
    if (!hasDirectText(el)) continue;
    textElements++;

    const family = s.fontFamily.replace(/\s*,\s*/g, ", ").trim();
    if (family) inc(fontFamilies, family);

    const fs = parseFloat(s.fontSize);
    if (Number.isFinite(fs) && fs > 0) {
      const fsRounded = Math.round(fs * 100) / 100;
      inc(fontSizes, String(fsRounded));

      const lhRaw = s.lineHeight;
      if (lhRaw && lhRaw !== "normal" && lhRaw.endsWith("px")) {
        const lh = parseFloat(lhRaw);
        if (Number.isFinite(lh) && lh > 0) {
          const ratio = Math.round((lh / fs) * 100) / 100;
          const pairKey = `${Math.round(fsRounded * 10) / 10}|${ratio}`;
          const prev = lineHeightRatios.get(pairKey);
          if (prev) prev.count++;
          else lineHeightRatios.set(pairKey, { fontSize: Math.round(fsRounded * 10) / 10, ratio, count: 1 });
        }
      }
    }

    if (s.fontWeight) inc(fontWeights, String(s.fontWeight));

    const fg = parseRgb(s.color);
    if (fg && fg.a > 0) inc(textColors, normRgbKey(fg));
  }

  return {
    visibleElements,
    textElements,
    fontFamilies: Object.fromEntries(fontFamilies),
    fontSizes: Object.fromEntries(fontSizes),
    fontWeights: Object.fromEntries(fontWeights),
    lineHeightRatios: [...lineHeightRatios.values()],
    textColors: Object.fromEntries(textColors),
    bgColors: Object.fromEntries(bgColors),
    radii: Object.fromEntries(radii),
    shadows: Object.fromEntries(shadows),
  };
}

// ---------- 颜色与数值近似合并 ----------
const RGB_STRICT = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+)(%?))?\s*\)$/i;

function parseRgbString(str) {
  const m = String(str || "").trim().match(RGB_STRICT);
  if (!m) return null;
  const r = Math.round(Number(m[1]));
  const g = Math.round(Number(m[2]));
  const b = Math.round(Number(m[3]));
  let a = 1;
  if (m[4] !== undefined) a = m[5] ? Number(m[4]) / 100 : Number(m[4]);
  if (![r, g, b, a].every(Number.isFinite)) return null;
  return { r, g, b, a: Math.round(Math.max(0, Math.min(1, a)) * 1000) / 1000 };
}

function rgbToHex({ r, g, b }) {
  const hex = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");
  return `#${hex(r)}${hex(g)}${hex(b)}`;
}

function formatColor(c) {
  return c.a >= 0.995 ? rgbToHex(c) : `rgba(${c.r}, ${c.g}, ${c.b}, ${Number(c.a.toFixed(2))})`;
}

function rgbToHsl({ r, g, b }) {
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

function mergeNumericEntries(entries, tolerance, suffix = "px") {
  // 按使用次数降序聚类，确保主用令牌作为代表值。
  const sorted = [...entries].sort((a, b) => b.count - a.count || a.num - b.num);
  const clusters = [];
  for (const item of sorted) {
    let best = null;
    let bestDist = Infinity;
    for (const cl of clusters) {
      const d = Math.abs(item.num - cl.num);
      if (d <= tolerance && d < bestDist) {
        best = cl;
        bestDist = d;
      }
    }
    if (best) {
      best.count += item.count;
      best.rawValues.add(item.raw);
      if (item.page) best.pages.add(item.page);
    } else {
      clusters.push({
        num: item.num,
        value: item.num >= 9999 ? "9999px" : `${Number(item.num.toFixed(2))}${suffix}`,
        count: item.count,
        rawValues: new Set([item.raw]),
        pages: new Set(item.page ? [item.page] : []),
      });
    }
  }
  return clusters
    .sort((a, b) => b.count - a.count || a.num - b.num)
    .map((cl) => ({
      value: cl.value,
      num: cl.num,
      count: cl.count,
      mergedFrom: [...cl.rawValues],
      pages: [...cl.pages],
    }));
}

function mergeColorEntries(entries) {
  const parsed = entries
    .map((e) => ({ ...e, rgba: parseRgbString(e.raw) }))
    .filter((e) => e.rgba)
    .sort((a, b) => b.count - a.count || a.raw.localeCompare(b.raw));

  const clusters = [];
  for (const item of parsed) {
    let best = null;
    let bestDist = Infinity;
    for (const cl of clusters) {
      const dist = Math.hypot(item.rgba.r - cl.rgba.r, item.rgba.g - cl.rgba.g, item.rgba.b - cl.rgba.b);
      const alphaDiff = Math.abs(item.rgba.a - cl.rgba.a);
      if (dist <= 12 && alphaDiff <= 0.05 && dist < bestDist) {
        best = cl;
        bestDist = dist;
      }
    }
    if (best) {
      best.count += item.count;
      best.rawValues.add(item.raw);
      if (item.page) best.pages.add(item.page);
      if (item.role) best.roles.add(item.role);
    } else {
      clusters.push({
        rgba: item.rgba,
        value: formatColor(item.rgba),
        count: item.count,
        rawValues: new Set([item.raw]),
        pages: new Set(item.page ? [item.page] : []),
        roles: new Set(item.role ? [item.role] : []),
      });
    }
  }
  return clusters
    .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value))
    .map((cl) => ({
      value: cl.value,
      rgba: cl.rgba,
      count: cl.count,
      mergedFrom: [...cl.rawValues],
      pages: [...cl.pages],
      roles: [...cl.roles],
    }));
}

function mergeExactEntries(entries) {
  const map = new Map();
  for (const item of entries) {
    let slot = map.get(item.raw);
    if (!slot) {
      slot = { value: item.raw, count: 0, pages: new Set() };
      map.set(item.raw, slot);
    }
    slot.count += item.count;
    if (item.page) slot.pages.add(item.page);
  }
  return [...map.values()]
    .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value))
    .map((s) => ({ value: s.value, count: s.count, pages: [...s.pages] }));
}

function toEntries(obj, page = null, extra = {}) {
  return Object.entries(obj || {}).map(([raw, count]) => ({ raw, num: Number(raw), count, page, ...extra }));
}

function buildTypeScale(mergedFontSizes) {
  if (!mergedFontSizes.length) return [];
  const total = mergedFontSizes.reduce((sum, x) => sum + x.count, 0);
  const byUsage = [...mergedFontSizes].sort((a, b) => b.count - a.count || b.num - a.num);

  const selected = [];
  let acc = 0;
  for (const item of byUsage) {
    selected.push(item);
    acc += item.count;
    if (total > 0 && acc / total >= 0.9) break;
  }

  // 从大到小映射到 显示 / 标题 / 小标题 / 正文 / 辅助文字，优先以常规正文区间的最高频字号作为“正文”锚点。
  const desc = [...selected].sort((a, b) => b.num - a.num);
  const bodyCandidate =
    byUsage.find((x) => x.num >= 14 && x.num <= 18) ||
    byUsage.find((x) => x.num >= 13 && x.num <= 18) ||
    byUsage[0];
  const bodyIdx = desc.findIndex((x) => x.value === bodyCandidate.value);

  const roles = new Array(desc.length);
  if (desc.length === 1) {
    roles[0] = "正文";
  } else if (desc.length === 2) {
    if (desc[0].num >= 22) {
      roles[0] = "标题";
      roles[1] = "正文";
    } else {
      roles[0] = "正文";
      roles[1] = "辅助文字";
    }
  } else {
    roles[bodyIdx] = "正文";
    for (let i = bodyIdx + 1; i < desc.length; i++) roles[i] = "辅助文字";
    const aboveCount = bodyIdx;
    if (aboveCount === 1) {
      roles[0] = desc[0].num >= 36 ? "显示" : "标题";
    } else if (aboveCount === 2) {
      if (desc[0].num >= 32) {
        roles[0] = "显示";
        roles[1] = "标题";
      } else {
        roles[0] = "标题";
        roles[1] = "小标题";
      }
    } else if (aboveCount >= 3) {
      roles[0] = "显示";
      const midSplit = Math.ceil(aboveCount / 2);
      for (let i = 1; i < aboveCount; i++) {
        roles[i] = i < midSplit ? "标题" : "小标题";
      }
    }
  }

  return desc.map((item, i) => ({
    role: roles[i],
    value: item.value,
    num: item.num,
    count: item.count,
    share: total > 0 ? Math.round((item.count / total) * 1000) / 10 : 0,
  }));
}

function analyzeSinglePage(page, raw) {
  const merged = {
    fontFamilies: mergeExactEntries(toEntries(raw.fontFamilies, page)),
    fontSizes: mergeNumericEntries(toEntries(raw.fontSizes, page), 0.5, "px"),
    fontWeights: mergeExactEntries(toEntries(raw.fontWeights, page)),
    textColors: mergeColorEntries(toEntries(raw.textColors, page, { role: "text" })),
    bgColors: mergeColorEntries(toEntries(raw.bgColors, page, { role: "bg" })),
    radii: mergeNumericEntries(toEntries(raw.radii, page), 1, "px"),
    shadows: mergeExactEntries(toEntries(raw.shadows, page)),
  };

  const thresholdChecks = LIMITS.map(({ key, label, threshold }) => {
    const current = merged[key].length;
    return { key, label, current, threshold, exceeded: current > threshold };
  });

  const orphans = {
    fontSizes: merged.fontSizes.filter((x) => x.count === 1).map((x) => x.value),
    textColors: merged.textColors.filter((x) => x.count === 1).map((x) => x.value),
    bgColors: merged.bgColors.filter((x) => x.count === 1).map((x) => x.value),
    radii: merged.radii.filter((x) => x.count === 1).map((x) => x.value),
  };

  const typeScale = buildTypeScale(merged.fontSizes);

  const lineHeightAnomalies = (raw.lineHeightRatios || [])
    .filter((item) => item.fontSize >= 12 && (item.ratio < 1.2 || item.ratio > 1.9))
    .sort((a, b) => b.count - a.count || a.fontSize - b.fontSize)
    .map((item) => ({
      fontSize: `${item.fontSize}px`,
      ratio: item.ratio,
      count: item.count,
      issue: item.ratio < 1.2 ? "偏紧 (<1.2)" : "偏松 (>1.9)",
    }));

  return {
    page,
    visibleElements: raw.visibleElements,
    textElements: raw.textElements,
    merged,
    thresholdChecks,
    orphans,
    typeScale,
    lineHeightAnomalies,
  };
}

function buildCrossPageComparison(rawPages) {
  if (rawPages.length < 2) return null;

  const categories = [
    { key: "fontFamilies", label: "字体族", merge: (list) => mergeExactEntries(list) },
    { key: "fontSizes", label: "字号", merge: (list) => mergeNumericEntries(list, 0.5, "px") },
    { key: "fontWeights", label: "字重", merge: (list) => mergeExactEntries(list) },
    { key: "textColors", label: "文字颜色", merge: (list) => mergeColorEntries(list) },
    { key: "bgColors", label: "背景颜色", merge: (list) => mergeColorEntries(list) },
    { key: "radii", label: "圆角", merge: (list) => mergeNumericEntries(list, 1, "px") },
    { key: "shadows", label: "阴影", merge: (list) => mergeExactEntries(list) },
  ];

  const comparison = {};
  for (const cat of categories) {
    const combined = rawPages.flatMap(({ page, raw }) => toEntries(raw[cat.key], page));
    const clusters = cat.merge(combined);
    const shared = clusters
      .filter((cl) => cl.pages.length >= 2)
      .map((cl) => ({ value: cl.value, count: cl.count, pages: cl.pages }));
    const unique = clusters
      .filter((cl) => cl.pages.length === 1)
      .map((cl) => ({ value: cl.value, count: cl.count, page: cl.pages[0] }));
    comparison[cat.key] = { label: cat.label, shared, unique };
  }
  return comparison;
}

// 多页时，本页只用了一次、别的页面也在用的值不算孤儿：它是共用值，只是这一页碰巧用得少。
function reclassifySharedOrphans(analyzedPages, crossPage) {
  if (!crossPage) return;
  for (const p of analyzedPages) {
    p.sharedOnce = {};
    for (const key of ["fontSizes", "textColors", "bgColors", "radii"]) {
      const sharedValues = new Set(crossPage[key].shared.map((x) => x.value));
      const orphans = [];
      const sharedOnce = [];
      for (const value of p.orphans[key]) (sharedValues.has(value) ? sharedOnce : orphans).push(value);
      p.orphans[key] = orphans;
      p.sharedOnce[key] = sharedOnce;
    }
  }
}

// ---------- 生成可放入 DESIGN.md 的 Markdown 草稿 ----------
function inferFontVarName(family, index, usedNames) {
  const lower = family.toLowerCase();
  let base = "--font-sans";
  if (/\b(?:mono|code|consolas|menlo|fira code|jetbrains|courier)\b/.test(lower)) base = "--font-mono";
  else if (/\b(?:serif|georgia|times|songti|simsun|garamond|playfair|merriweather)\b/.test(lower) && !/sans-serif/.test(lower)) {
    base = "--font-serif";
  }
  let name = base;
  let n = 2;
  while (usedNames.has(name)) name = `${base}-${n++}`;
  usedNames.add(name);
  return `${name}（推断）`;
}

function inferScaleVarName(role, usedNames) {
  const map = {
    显示: "--text-display",
    标题: "--text-heading",
    小标题: "--text-subheading",
    正文: "--text-body",
    辅助文字: "--text-caption",
  };
  const base = map[role] || "--text-size";
  let name = base;
  let n = 2;
  while (usedNames.has(name)) name = `${base}-${n++}`;
  usedNames.add(name);
  return `${name}（推断）`;
}

function buildMarkdownDraft(rawPages) {
  const allFontFamilies = mergeExactEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.fontFamilies, page)));
  const allFontSizes = mergeNumericEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.fontSizes, page)), 0.5, "px");
  const allTextColors = mergeColorEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.textColors, page, { role: "text" })));
  const allBgColors = mergeColorEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.bgColors, page, { role: "bg" })));
  const allColors = mergeColorEntries([
    ...rawPages.flatMap(({ page, raw }) => toEntries(raw.textColors, page, { role: "text" })),
    ...rawPages.flatMap(({ page, raw }) => toEntries(raw.bgColors, page, { role: "bg" })),
  ]);
  const allRadii = mergeNumericEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.radii, page)), 1, "px");
  const allShadows = mergeExactEntries(rawPages.flatMap(({ page, raw }) => toEntries(raw.shadows, page)));

  const lines = [];
  lines.push("# 设计令牌草稿（DESIGN.md 参考）");
  lines.push("");
  lines.push("> 说明：以下数值均从现有页面实测统计得出，所有标注“（推断）”的变量名与层级名称均为按使用频次和色彩特征自动推断，合入项目正式 DESIGN.md 前请人工核对并定名。");
  lines.push("");

  // 1. 字体
  lines.push("## 字体");
  lines.push("");
  lines.push("| 建议 CSS 变量 | 字体族 | 使用次数 |");
  lines.push("| --- | --- | ---: |");
  const usedFonts = new Set();
  for (const [i, f] of allFontFamilies.slice(0, 6).entries()) {
    lines.push(`| \`${inferFontVarName(f.value, i, usedFonts)}\` | ${f.value.replace(/\|/g, "\\|")} | ${f.count} |`);
  }
  if (!allFontFamilies.length) lines.push("| - | 未采集到字体族 | 0 |");
  lines.push("");

  // 2. 字号阶梯
  const scale = buildTypeScale(allFontSizes);
  lines.push("## 字号阶梯");
  lines.push("");
  lines.push("| 层级（推断） | 建议 CSS 变量 | 字号 | 使用次数 | 占比 |");
  lines.push("| --- | --- | --- | ---: | ---: |");
  const usedScaleVars = new Set();
  for (const tier of scale) {
    lines.push(`| ${tier.role}（推断） | \`${inferScaleVarName(tier.role, usedScaleVars)}\` | ${tier.value} | ${tier.count} | ${tier.share}% |`);
  }
  if (!scale.length) lines.push("| - | - | 未采集到字号 | 0 | 0% |");
  lines.push("");

  // 3. 颜色
  const topText = allTextColors[0]?.value;
  const mutedText = allTextColors.find((c) => c.value !== topText && rgbToHsl(c.rgba).s < 30)?.value;
  const topBg = allBgColors[0]?.value;
  const surfaceBg = allBgColors.find((c) => c.value !== topBg && rgbToHsl(c.rgba).s < 30)?.value;

  const accentCandidates = allColors
    .filter((c) => {
      const hsl = rgbToHsl(c.rgba);
      return hsl.s >= 35 && hsl.l >= 15 && hsl.l <= 85;
    })
    .sort((a, b) => b.count - a.count);
  const mainAccent = accentCandidates[0]?.value;

  const usedColorVars = new Set();
  let accentIdx = 2;
  let neutralIdx = 1;
  function assignColorVar(c) {
    const hsl = rgbToHsl(c.rgba);
    const isVivid = hsl.s >= 35 && hsl.l >= 15 && hsl.l <= 85;
    let base;
    if (c.value === topText && !usedColorVars.has("--color-text")) base = "--color-text";
    else if (c.value === topBg && !usedColorVars.has("--color-bg")) base = "--color-bg";
    else if (c.value === mainAccent && !usedColorVars.has("--color-accent")) base = "--color-accent";
    else if (c.value === mutedText && !usedColorVars.has("--color-text-muted")) base = "--color-text-muted";
    else if (c.value === surfaceBg && !usedColorVars.has("--color-surface")) base = "--color-surface";
    else if (isVivid) base = `--color-accent-${accentIdx++}`;
    else base = `--color-neutral-${neutralIdx++}`;
    usedColorVars.add(base);
    return `${base}（推断）`;
  }

  lines.push("## 颜色");
  lines.push("");
  lines.push("| 建议 CSS 变量 | 色值 | 出现位置 | 使用次数 |");
  lines.push("| --- | --- | --- | ---: |");
  for (const c of allColors.slice(0, 14)) {
    const pos = c.roles.includes("text") && c.roles.includes("bg") ? "文字 + 背景" : c.roles.includes("text") ? "文字" : "背景";
    lines.push(`| \`${assignColorVar(c)}\` | \`${c.value}\` | ${pos} | ${c.count} |`);
  }
  if (!allColors.length) lines.push("| - | 未采集到 rgb/rgba 颜色 | - | 0 |");
  lines.push("");

  // 4. 圆角
  const sortedRadii = [...allRadii].sort((a, b) => a.num - b.num);
  lines.push("## 圆角");
  lines.push("");
  lines.push("| 建议 CSS 变量 | 取值 | 使用次数 |");
  lines.push("| --- | --- | ---: |");
  const radiusLabels = ["--radius-sm", "--radius-md", "--radius-lg", "--radius-xl"];
  let rIdx = 0;
  for (const r of sortedRadii) {
    const varName = r.num >= 999 ? "--radius-full（推断）" : `${radiusLabels[rIdx] || `--radius-${rIdx + 1}`}（推断）`;
    if (r.num < 999) rIdx++;
    lines.push(`| \`${varName}\` | ${r.value} | ${r.count} |`);
  }
  if (!sortedRadii.length) lines.push("| - | 未采集到非零圆角 | 0 |");
  lines.push("");

  // 5. 阴影
  lines.push("## 阴影");
  lines.push("");
  lines.push("| 建议 CSS 变量 | 原值 | 使用次数 |");
  lines.push("| --- | --- | ---: |");
  for (const [i, sh] of allShadows.slice(0, 8).entries()) {
    lines.push(`| \`--shadow-${i + 1}（推断）\` | \`${sh.value.replace(/\|/g, "\\|")}\` | ${sh.count} |`);
  }
  if (!allShadows.length) lines.push("| - | 无盒阴影 | 0 |");
  lines.push("");

  return lines.join("\n");
}

// ---------- 终端中文报告格式化 ----------
function displayWidth(str) {
  let w = 0;
  for (const ch of String(str)) {
    const code = ch.codePointAt(0);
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
  const fmt = (row) => row.map((cell, i) => padEndDisplay(cell ?? "", widths[i])).join(" | ");
  return [fmt(headers), sep, ...rows.map(fmt)].join("\n");
}

function shortPageLabels(pages) {
  const bases = pages.map((p) => (/^https?:\/\//i.test(p) ? p : basename(p)));
  const unique = new Set(bases).size === bases.length;
  const map = new Map();
  pages.forEach((p, i) => map.set(p, unique ? bases[i] : p));
  return map;
}

function printHumanReport(report, markdownText, outDir) {
  const labels = shortPageLabels(report.pages.map((p) => p.page));
  console.log(`令牌审计报告（视口：${report.size}）\n`);

  for (const p of report.pages) {
    console.log(`=== 页面：${labels.get(p.page)} ===`);
    console.log(`采样：可见元素 ${p.visibleElements} 个，含文字节点元素 ${p.textElements} 个\n`);

    console.log("【1. 数量与超标检查（合并近似值后）】");
    const limitRows = p.thresholdChecks.map((item) => [
      item.label,
      String(item.current),
      `<= ${item.threshold}`,
      item.exceeded ? "超标" : "正常",
    ]);
    console.log(renderTable(["指标", "当前数量", "阈值", "状态"], limitRows));
    console.log("");

    const cats = [["字号", "fontSizes"], ["文字颜色", "textColors"], ["背景颜色", "bgColors"], ["圆角", "radii"]];
    const hasSharedOnce = !!p.sharedOnce && cats.some(([, key]) => p.sharedOnce[key].length);
    console.log("【2. 孤儿值（合并后仅用 1 次，大概率是手写的偶然值）】");
    const orphanRows = cats.map(([label, key]) =>
      hasSharedOnce
        ? [label, p.orphans[key].join(", ") || "无", p.sharedOnce[key].join(", ") || "无"]
        : [label, p.orphans[key].join(", ") || "无"]);
    console.log(renderTable(hasSharedOnce ? ["类别", "只在本页出现一次", "本页一次，别的页面也在用"] : ["类别", "孤儿取值"], orphanRows));
    console.log("");

    console.log("【3. 建议字号阶梯（覆盖 >=90% 文字节点）】");
    if (p.typeScale.length) {
      const scaleRows = p.typeScale.map((t) => [t.role, t.value, String(t.count), `${t.share}%`]);
      console.log(renderTable(["建议层级", "字号", "节点数", "占比"], scaleRows));
    } else {
      console.log("未采集到可用字号。");
    }
    console.log("");

    console.log("【4. 行高异常（字号 >=12px 且行高比 <1.2 或 >1.9）】");
    if (p.lineHeightAnomalies.length) {
      const lhRows = p.lineHeightAnomalies.map((x) => [x.fontSize, String(x.ratio), x.issue, String(x.count)]);
      console.log(renderTable(["字号", "行高比", "提示", "次数"], lhRows));
    } else {
      console.log("未发现明显行高异常。");
    }
    console.log("");
  }

  if (report.crossPage) {
    console.log("=== 跨页一致性对比 ===");
    const rows = [];
    for (const cat of Object.values(report.crossPage)) {
      const sharedStr = cat.shared.map((x) => x.value).slice(0, 6).join(", ") || "无";
      const uniqueStr =
        cat.unique.map((x) => `${x.value}（仅 ${labels.get(x.page)}）`).join("；") || "无";
      rows.push([cat.label, sharedStr, uniqueStr]);
    }
    console.log(renderTable(["类别", "共用（>=2 页）", "单页独有（漂移嫌疑）"], rows));
    console.log("");
  }

  if (markdownText) {
    console.log("=== DESIGN.md 令牌草稿 ===\n");
    console.log(markdownText);
  }

  if (outDir) {
    const absOut = resolve(outDir);
    console.log(`JSON 已写入：${join(absOut, "tokens.json")}`);
    if (markdownText) console.log(`Markdown 草稿已写入：${join(absOut, "tokens.md")}`);
  }
}

// ---------- 主流程 ----------
async function main() {
  const { pages, size, json, markdown, outDir, wait } = parseArgs(process.argv.slice(2));
  const sizeLabel = size.name === `${size.width}x${size.height}` ? size.name : `${size.name} ${size.width}x${size.height}`;
  const sharedRoot = computeSharedRoot(pages);
  const rawPages = [];

  let session = null;
  try {
    for (const page of pages) {
      if (!session) {
        session = await openPage({ target: page, width: size.width, height: size.height, root: sharedRoot, wait });
      } else {
        await session.navigate({ target: page, width: size.width, height: size.height, root: sharedRoot, wait });
      }
      const raw = await session.evaluate(`(${collectTokensInBrowser.toString()})()`);
      rawPages.push({ page, raw });
    }
  } finally {
    if (session) await session.close();
  }

  const analyzedPages = rawPages.map(({ page, raw }) => analyzeSinglePage(page, raw));
  const crossPage = buildCrossPageComparison(rawPages);
  reclassifySharedOrphans(analyzedPages, crossPage);
  const markdownText = markdown ? buildMarkdownDraft(rawPages) : null;

  const report = {
    size: sizeLabel,
    pages: analyzedPages,
    ...(crossPage ? { crossPage } : {}),
    ...(markdownText ? { markdown: markdownText } : {}),
  };

  if (outDir) {
    const absOut = resolve(outDir);
    mkdirSync(absOut, { recursive: true });
    writeFileSync(join(absOut, "tokens.json"), JSON.stringify(report, null, 2) + "\n", "utf8");
    if (markdownText) {
      writeFileSync(join(absOut, "tokens.md"), markdownText + "\n", "utf8");
    }
  }

  if (json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    printHumanReport(report, markdownText, outDir);
  }
}

main().catch((error) => {
  fail(error instanceof Error ? error.message : String(error));
});

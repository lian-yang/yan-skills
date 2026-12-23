#!/usr/bin/env python3
"""yan- 技能的管理脚本：新建、检查、同步、列出、登记副本。

yan- 技能全部放在 ~/skills（可用 --root 或环境变量 YAN_SKILLS_ROOT 改）。
只依赖标准库，Python 3.9 及以上可运行；只写 ~/skills、各宿主的技能链接和指令文件里带标记的那一段，
不改动任何上游技能目录。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path

PREFIX = "yan-"
BLOCK_START = "<!-- yan-skills-recall:start -->"
BLOCK_END = "<!-- yan-skills-recall:end -->"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OK, WARN, FAIL = "OK", "WARN", "FAIL"
LEVEL_ORDER = {OK: 0, WARN: 1, FAIL: 2}

TEMPLATE = """---
name: {name}
description: "{upstream} 的个人扩展：<写清楚多了什么、什么情况下要用>。和 {upstream} 一起用，不单独替代它。"
metadata:
  extends: {upstream}
  upstream-tested: "{version}"
---
# {name}

{upstream} 的个人扩展，不替代它。先完整读取并遵循 {upstream_dir}/SKILL.md（下称上游；上游正文里的 `<skill>` 仍指上游目录），再按下面的条目调整。条目没提到的按上游；条目和上游冲突时，以这里的条目为准。

## 追加
- ……

## 替换
- 上游做法：……
- 改为：……

## 跳过
- ……

## 上游更新以后
运行 `python3 ~/skills/yan-skills/scripts/yan.py check {name}`，按提示复核上面的条目。
"""


class Ctx:
    def __init__(self, root: Path, home: Path) -> None:
        self.root = root
        self.home = home
        # ZCode 与 Codex 直接读 ~/.agents/skills；Claude Code 读 ~/.claude/skills。
        self.link_dirs = [home / ".agents" / "skills", home / ".claude" / "skills"]
        # 指令文件只更新已经存在的，不为没装的宿主新建全局指令。
        self.instructions = [home / ".zcode" / "AGENTS.md", home / ".codex" / "AGENTS.md"]
        self.upstream_dir = home / ".agents" / "skills"


def unquote(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def frontmatter(text: str) -> dict:
    """读 SKILL.md 开头的 YAML：只取顶层键和一层嵌套映射，够读 name、metadata.version、metadata.extends。"""
    m = re.match(r"^---\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.S)
    if not m:
        return {}
    data, parent = {}, None
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1].isspace():
            km = re.match(r"\s+([A-Za-z0-9_.-]+):\s*(.*)$", line)
            if parent is not None and km:
                data[parent][km.group(1)] = unquote(km.group(2))
            continue
        km = re.match(r"([A-Za-z0-9_.-]+):(.*)$", line)
        if not km:
            continue
        key, raw = km.group(1), km.group(2).strip()
        if raw == "":
            data[key] = {}
            parent = key
        else:
            data[key] = unquote(raw)
            parent = None
    return data


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def read_json(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"读不了 {path}：{e}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path} 的顶层应是一个对象")
    return data


def write_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".yan-tmp")
    tmp.write_text(text, encoding="utf-8")
    if path.exists():
        # 保持原文件的权限位：有的全局指令文件被设成了仅自己可读写，替换时不能改掉。
        os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
    os.replace(tmp, path)


def tilt(path: Path, home: Path) -> str:
    try:
        return "~/" + str(path.relative_to(home))
    except ValueError:
        return str(path)


def discover(ctx: Ctx) -> list:
    if not ctx.root.is_dir():
        raise SystemExit(f"技能目录不存在：{ctx.root}")
    skills = []
    for d in sorted(ctx.root.iterdir()):
        if d.is_symlink() or not d.is_dir() or d.name.startswith("."):
            continue
        if not (d / "SKILL.md").exists():
            continue
        fm = frontmatter((d / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
        meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
        up_path = d / "upstream.json"
        skills.append({
            "dir": d,
            "name": d.name,
            "fm": fm,
            "meta": meta,
            "extends": str(meta.get("extends") or "").strip() or None,
            "up": read_json(up_path) if up_path.exists() else None,
        })
    return skills


def pick(skills: list, names: list) -> list:
    known = {s["name"] for s in skills}
    for n in names:
        if n not in known:
            raise SystemExit(f"没有叫 {n} 的 yan- 技能（现有：{', '.join(sorted(known)) or '无'}）")
    return [s for s in skills if not names or s["name"] in names]


def validate_name(name: str) -> list:
    out = []
    if not name.startswith(PREFIX):
        out.append((FAIL, f"名字没有 {PREFIX} 前缀：{name}"))
    if name.endswith("-ext"):
        out.append((FAIL, "不用 ext 后缀，换个说明用途的名字"))
    if len(name) > 64 or not NAME_RE.match(name):
        out.append((FAIL, "名字只能用小写字母、数字和单个连字符，且不超过 64 个字符"))
    return out


def resolve(ctx: Ctx, raw: str) -> Path:
    """把配置里的路径解析成绝对路径：开头的 ~ 按本次的 --home 展开，不按进程的家目录。"""
    raw = str(raw)
    if raw == "~":
        return ctx.home
    if raw.startswith("~/"):
        return ctx.home / raw[2:]
    return Path(raw).expanduser()


def upstream_target(ctx: Ctx, skill: dict):
    up = skill["up"] or {}
    if up.get("upstream_dir"):
        return resolve(ctx, up["upstream_dir"])
    return ctx.upstream_dir / str(skill["extends"])


def upstream_version(target: Path):
    path = target / "SKILL.md"
    if not path.exists():
        return None
    fm = frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    v = meta.get("version") or fm.get("version")
    if not v:
        return None
    return str(v).strip() or None


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def export_exists(path: Path, name: str) -> bool:
    src = path.read_text(encoding="utf-8", errors="replace")
    direct = re.search(r"\bexport\s+(?:default\s+)?(?:async\s+)?(?:function\*?|const|let|var|class)\s+" + re.escape(name) + r"\b", src)
    listed = any(re.search(r"\b" + re.escape(name) + r"\b", m) for m in re.findall(r"\bexport\s*\{[^}]*\}", src))
    return bool(direct or listed)


def check_uses(ctx: Ctx, uses: list) -> list:
    """核对依赖的其他技能：装没装、登记的文件和原文在不在、版本变没变。扩展技能和独立技能共用。"""
    out = []
    for dep in uses:
        dep_name = str(dep.get("name", ""))
        optional = bool(dep.get("optional"))
        dep_dir = resolve(ctx, dep.get("dir") or "~/.agents/skills/" + dep_name)
        if not (dep_dir / "SKILL.md").exists():
            if optional:
                out.append((OK, f"可选依赖 {dep_name} 没装。入口里写明了没装时怎么做就行"))
            else:
                out.append((FAIL, f"用到的前置技能 {dep_name} 不在 {tilt(dep_dir, ctx.home)}（没装，或 dir 写错）"))
            continue
        bad = []
        for rel in dep.get("files", []):
            if not (dep_dir / rel).exists():
                bad.append(f"前置技能 {dep_name} 里找不到 {rel}")
        for a in dep.get("anchors", []):
            path = dep_dir / str(a.get("file", ""))
            body = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
            if norm_ws(str(a.get("text", ""))) not in norm_ws(body):
                bad.append(f"前置技能 {dep_name} 的 {a.get('file')} 里找不到「{str(a.get('text', ''))[:60]}」。{a.get('note') or '引用它的条目要改'}")
        out += [(FAIL, msg) for msg in bad]
        tested = str(dep.get("tested_version") or "").strip() or None
        current = upstream_version(dep_dir)
        if not bad:
            kind = "可选依赖 " if optional else "依赖 "
            out.append((OK, f"{kind}{dep_name}{(' ' + current) if current else ''}：{len(dep.get('files', []))} 个文件、{len(dep.get('anchors', []))} 处原文都在"))
        if tested and current and current != tested:
            out.append((WARN, f"前置技能 {dep_name} 的版本变了：登记时是 {tested}，现在是 {current}。对照新版复核引用它的条目，确认后更新 tested_version"))
        elif tested and not current:
            out.append((WARN, f"前置技能 {dep_name} 的 SKILL.md 没有声明版本，登记的 tested_version {tested} 没法比对；删掉它，靠文件和原文核对"))
    return out


def check_skill(ctx: Ctx, s: dict) -> list:
    out = []
    if (s["dir"] / "SKILL.md").read_text(encoding="utf-8", errors="replace").strip() == "":
        return [(FAIL, "SKILL.md 是空的")]
    declared = str(s["fm"].get("name") or "").strip()
    out += validate_name(s["name"])
    if declared != s["name"]:
        out.append((FAIL, f"SKILL.md 里的 name 是「{declared}」，和目录名「{s['name']}」不一致"))
    if not str(s["fm"].get("description") or "").strip():
        out.append((FAIL, "SKILL.md 缺少 description"))
    if not s["extends"]:
        if s["up"]:
            # 独立技能也可以带 upstream.json，但只用来登记它调用的其他技能（uses）和进全局清单的一句话（recall）；
            # 没有上游时 files、anchors 这些无处依附。不依赖别的技能的，uses 写空数组，靠 recall 进清单。
            stray = [k for k in ("files", "anchors", "exports", "copies", "tested_version") if s["up"].get(k)]
            if not (s["up"].get("uses") or str(s["up"].get("recall") or "").strip()) or stray:
                out.append((FAIL, "不是扩展技能，upstream.json 里只登记 uses（依赖的其他技能）和 recall（进全局清单的一句话）；要登记 files、anchors，先补上 metadata.extends"))
            out += check_uses(ctx, s["up"].get("uses", []))
        out += check_links(ctx, s)
        return out
    if not s["up"]:
        out.append((WARN, "metadata.extends 指向上游，但缺少 upstream.json，没法核对依赖"))
        out += check_links(ctx, s)
        return out

    up = s["up"]
    if str(up.get("extends") or s["extends"]) != s["extends"]:
        out.append((WARN, f"upstream.json 的 extends 是「{up.get('extends')}」，和 SKILL.md 的「{s['extends']}」不一致"))
    target = upstream_target(ctx, s)
    if not (target / "SKILL.md").exists():
        out.append((FAIL, f"找不到上游技能：{target} 里没有 SKILL.md（没装、被改名，或 upstream_dir 写错）"))
        out += check_links(ctx, s)
        return out
    out.append((OK, f"上游目录 {tilt(target, ctx.home)}"))

    current = upstream_version(target)
    tested = str(up.get("tested_version") or s["meta"].get("upstream-tested") or "").strip() or None
    if current and tested and current != tested:
        out.append((WARN, f"上游版本变了：写扩展时核对的是 {tested}，现在是 {current}。逐条复核「替换」「跳过」还成立吗，确认后把 tested_version 改成 {current}"))
    elif current and not tested:
        out.append((WARN, f"没有记录核对过的上游版本（上游现在是 {current}），在 upstream.json 里补 tested_version"))
    elif not current:
        out.append((WARN, "上游 SKILL.md 没有声明版本，没法比对版本；靠下面的锚点判断"))

    for rel in up.get("files", []):
        if not (target / rel).exists():
            out.append((FAIL, f"上游文件不在了：{rel}。用到它的条目要重写"))
    for a in up.get("anchors", []):
        path = target / str(a.get("file", ""))
        if not path.exists():
            out.append((FAIL, f"锚点所在文件不在了：{a.get('file')}"))
            continue
        body = norm_ws(path.read_text(encoding="utf-8", errors="replace"))
        if norm_ws(str(a.get("text", ""))) not in body:
            out.append((FAIL, f"锚点失效：{a.get('file')} 里找不到「{str(a.get('text', ''))[:60]}」。{a.get('note') or '对应的替换或跳过条目要重写'}"))
    for e in up.get("exports", []):
        path = target / str(e.get("file", ""))
        if not path.exists():
            out.append((FAIL, f"导入的上游模块不在了：{e.get('file')}"))
        elif not export_exists(path, str(e.get("name", ""))):
            out.append((FAIL, f"上游模块 {e.get('file')} 不再导出 {e.get('name')}，包装脚本要改"))
    for c in up.get("copies", []):
        src, local = target / str(c.get("from", "")), s["dir"] / str(c.get("file", ""))
        if not local.exists():
            out.append((FAIL, f"登记过的副本不在了：{c.get('file')}"))
        elif not src.exists():
            out.append((WARN, f"副本 {c.get('file')} 的上游原件 {c.get('from')} 已被删除，副本要自己维护"))
        elif file_hash(src) != c.get("upstream_sha256"):
            out.append((WARN, f"上游的 {c.get('from')} 在复制之后改过，复核副本 {c.get('file')} 要不要跟着改"))
    out += check_uses(ctx, up.get("uses", []))
    out += check_links(ctx, s)
    return out


def check_links(ctx: Ctx, s: dict) -> list:
    out = []
    for d in ctx.link_dirs:
        link = d / s["name"]
        if link.is_symlink():
            if link.resolve() != s["dir"].resolve():
                out.append((WARN, f"{tilt(link, ctx.home)} 指向别处（{os.readlink(link)}），确认不是别人的链接后用 sync --force 改回"))
        elif link.exists():
            out.append((FAIL, f"{tilt(link, ctx.home)} 是同名实体而不是链接，不覆盖；确认它没在用再手动处理"))
        else:
            out.append((WARN, f"{tilt(link, ctx.home)} 还没链接，运行 sync"))
    return out


def route_line(s: dict) -> str:
    if s["extends"]:
        return f"| {s['extends']} | {s['name']} |"
    recall = str((s["up"] or {}).get("recall") or "").strip()
    return f"- {recall}" if recall else ""


def trigger_line(s: dict) -> str:
    when = (s["up"] or {}).get("route_when")
    if s["extends"] and when:
        return f"- {when}，先读 `{s['extends']}`，再读 `{s['name']}`。"
    return ""


def build_block(ctx: Ctx, skills: list) -> str:
    extensions = sorted((s for s in skills if s["extends"]), key=lambda s: (s["extends"], s["name"]))
    lines = [
        "## yan- 扩展技能",
        f"- `{PREFIX}` 开头的技能是本机对上游技能的个人扩展，源码在 `{tilt(ctx.root, ctx.home)}`，不改动上游技能目录。",
        "- 用到下表左列的上游技能时（点名调用或自动选用都算）：先按上游技能自己的流程读取它，再读取右列的扩展并一并遵守。扩展没提到的按上游，冲突时以扩展为准。",
    ]
    if any(s["name"] == "yan-skills" for s in skills):
        lines.append("- 新建、检查、同步这些扩展，用 `yan-skills` 技能。")
    lines.extend(filter(None, map(trigger_line, extensions)))
    if extensions:
        lines += ["", "| 上游技能 | 扩展 |", "| --- | --- |"]
        lines.extend(route_line(s) for s in extensions)
    notes = [line for s in skills if not s["extends"] and (line := route_line(s))]
    if notes:
        lines += ["", "## yan- 独立技能"] + notes
    return "\n".join(lines)


def sync(ctx: Ctx, skills: list, force: bool, dry: bool, block_skills: list = None) -> list:
    """链接 skills 里的技能。清单是全局的，按 block_skills（默认同 skills）生成。"""
    log = []
    for s in skills:
        for d in ctx.link_dirs:
            link = d / s["name"]
            want = os.path.relpath(s["dir"], d)
            if link.is_symlink():
                if os.readlink(link) == want or link.resolve() == s["dir"].resolve():
                    continue
                if not force:
                    log.append(f"跳过 {tilt(link, ctx.home)}：它指向 {os.readlink(link)}。确认可以替换后加 --force")
                    continue
                if not dry:
                    link.unlink()
                log.append(f"替换 {tilt(link, ctx.home)} → {want}")
            elif link.exists():
                log.append(f"跳过 {tilt(link, ctx.home)}：同名实体已存在，不覆盖")
                continue
            elif not dry:
                d.mkdir(parents=True, exist_ok=True)
            if not link.exists() and not link.is_symlink():
                if not dry:
                    os.symlink(want, link)
                log.append(f"链接 {tilt(link, ctx.home)} → {want}")
    # 只同步一部分技能时清单也按全部技能生成，否则别的扩展的对应行会被冲掉。
    block = BLOCK_START + "\n" + build_block(ctx, block_skills if block_skills is not None else skills) + "\n" + BLOCK_END
    for path in ctx.instructions:
        if not path.exists():
            continue
        # 读写同一实际文件，保留宿主指向共享指令的软链接。
        target = path.resolve(strict=True)
        text = target.read_text(encoding="utf-8")
        if BLOCK_START in text and BLOCK_END in text:
            i, j = text.index(BLOCK_START), text.index(BLOCK_END) + len(BLOCK_END)
            if text[i:j] == block:
                log.append(f"清单未变：{tilt(path, ctx.home)}")
                continue
            new = text[:i] + block + text[j:]
            action = "更新清单"
        else:
            new = text.rstrip("\n") + "\n\n" + block + "\n"
            action = "追加清单"
        if not dry:
            write_text(target, new)
        log.append(f"{action}：{tilt(target, ctx.home)}")
    return log


def default_name(ctx: Ctx, upstream_name: str) -> str:
    """扩展名不带上游的品牌前缀：oil-ui 的扩展叫 yan-ui，rankup 的扩展叫 yan-rankup。

    同一前缀下装了三个以上技能时，这个前缀多半是品牌前缀，这时不替用户猜名字。
    """
    first, _, rest = upstream_name.partition("-")
    if rest and ctx.upstream_dir.is_dir():
        family = [d.name for d in ctx.upstream_dir.iterdir() if d.is_dir() and d.name.startswith(first + "-")]
        if len(family) >= 3:
            raise SystemExit(f"「{first}」是上游的品牌前缀（同前缀的技能还有 {len(family) - 1} 个）。扩展名不带上游品牌前缀，请加 --name {PREFIX}{rest}")
    return PREFIX + upstream_name


def create(ctx: Ctx, upstream_name: str, name: str) -> int:
    target = ctx.upstream_dir / upstream_name
    if not (target / "SKILL.md").exists():
        raise SystemExit(f"找不到上游技能：{target} 里没有 SKILL.md")
    problems = validate_name(name)
    if problems:
        raise SystemExit(problems[0][1])
    d = ctx.root / name
    if d.exists():
        raise SystemExit(f"{d} 已经存在，不覆盖")
    version = upstream_version(target) or ""
    d.mkdir(parents=True)
    write_text(d / "SKILL.md", TEMPLATE.format(name=name, upstream=upstream_name, version=version, upstream_dir=tilt(target, ctx.home)))
    write_text(d / "upstream.json", json.dumps({
        "extends": upstream_name,
        "upstream_dir": tilt(target, ctx.home),
        "tested_version": version,
        "files": ["SKILL.md"],
        "anchors": [],
    }, ensure_ascii=False, indent=2) + "\n")
    print(f"已新建 {d}（上游 {upstream_name}，版本 {version or '未声明'}）。")
    print("接着：读完上游 SKILL.md 和要点名的参考文件，按「追加 / 替换 / 跳过」写条目；把条目依赖的上游文件和锚点登记进 upstream.json；然后运行 check 和 sync。")
    return 0


def record_copy(ctx: Ctx, s: dict, src_rel: str, dst_rel: str) -> int:
    src = upstream_target(ctx, s) / src_rel
    if not src.is_file():
        raise SystemExit(f"上游文件不存在：{src}")
    dst = s["dir"] / dst_rel
    if dst.exists():
        raise SystemExit(f"{dst} 已经存在，不覆盖")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    up = s["up"] or {"extends": s["extends"], "tested_version": None}
    copies = [c for c in up.get("copies", []) if c.get("file") != dst_rel]
    copies.append({"from": src_rel, "file": dst_rel, "upstream_sha256": file_hash(src),
                   "copied_at_version": upstream_version(upstream_target(ctx, s))})
    up["copies"] = sorted(copies, key=lambda c: c["file"])
    write_text(s["dir"] / "upstream.json", json.dumps(up, ensure_ascii=False, indent=2) + "\n")
    print(f"已复制 {src_rel} → {dst_rel}，并登记在 upstream.json。能包装就别复制：优先从扩展里调用上游脚本。")
    return 0


def check_routes(ctx: Ctx, skills: list, full: bool) -> dict:
    """逐项核对受管区。全量检查还要找已移除技能遗留的条目。"""
    issues = {s["name"]: [] for s in skills}
    expected = set(build_block(ctx, skills).splitlines()) if full else set()
    for path in ctx.instructions:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        body = text.partition(BLOCK_START)[2].partition(BLOCK_END)
        block = body[0].strip("\n") if body[1] else ""
        lines = block.splitlines()
        host = tilt(path, ctx.home)
        for skill in skills:
            for label, row in (("路由", route_line(skill)), ("触发说明", trigger_line(skill))):
                if not row:
                    continue
                count = lines.count(row)
                if count != 1:
                    reason = "缺失或内容过期" if not count else f"重复（{count} 条）"
                    issues[skill["name"]].append((WARN, f"{host} 的{label}{reason}，运行 sync"))
        if full and "yan-skills" in issues and set(lines) - expected:
            issues["yan-skills"].append((WARN, f"{host} 的管理区有过期或多余内容，运行 sync --dry-run 核对"))
    return issues


def cmd_check(ctx: Ctx, args) -> int:
    skills = pick(discover(ctx), args.names)
    routes = check_routes(ctx, skills, full=not args.names)
    result, worst = {}, OK
    for s in skills:
        rows = check_skill(ctx, s) + routes[s["name"]]
        result[s["name"]] = [{"level": lv, "message": msg} for lv, msg in rows]
        for lv, _ in rows:
            worst = max(worst, lv, key=lambda x: LEVEL_ORDER[x])
        if not args.json:
            print(s["name"] + (f"（扩展 {s['extends']}）" if s["extends"] else "（独立技能）"))
            for lv, msg in sorted(rows, key=lambda r: -LEVEL_ORDER[r[0]]):
                print(f"  [{lv}] {msg}")
    if args.json:
        print(json.dumps({"status": worst, "skills": result}, ensure_ascii=False, indent=2))
    elif len(skills) > 1:
        print(f"合计 {len(skills)} 个技能，结果：{worst}")
    return 1 if worst == FAIL else 0


def cmd_sync(ctx: Ctx, args) -> int:
    all_skills = [s for s in discover(ctx) if s["name"].startswith(PREFIX)]
    log = sync(ctx, pick(all_skills, args.names), args.force, args.dry_run, block_skills=all_skills)
    print(("\n".join(log) if log else "没有要同步的内容。") + ("\n（预演，没有写入）" if args.dry_run else ""))
    return 0


def cmd_new(ctx: Ctx, args) -> int:
    name = args.name or default_name(ctx, args.upstream)
    return create(ctx, args.upstream, name)


def cmd_copy(ctx: Ctx, args) -> int:
    s = pick(discover(ctx), [args.name])[0]
    if not s["extends"]:
        raise SystemExit("只有扩展技能才登记上游副本")
    return record_copy(ctx, s, args.src, args.to or args.src)


def cmd_list(ctx: Ctx, args) -> int:
    skills = discover(ctx)
    if not skills:
        print(f"{ctx.root} 下还没有技能")
        return 0
    for s in skills:
        if s["extends"]:
            target = upstream_target(ctx, s)
            current = upstream_version(target) if (target / "SKILL.md").exists() else "未安装"
            tested = str((s["up"] or {}).get("tested_version") or s["meta"].get("upstream-tested") or "?")
            head = f"{s['name']:<24} 扩展 {s['extends']}（核对时 {tested}，现在 {current}）"
        else:
            uses = (s["up"] or {}).get("uses") or []
            required = [u for u in uses if not u.get("optional")]
            optional = len(uses) - len(required)
            head = f"{s['name']:<24} 独立技能"
            if required:
                head += f"（依赖 {len(required)} 个技能{'，另有 ' + str(optional) + ' 个可选' if optional else ''}）"
            elif optional:
                head += f"（用到 {optional} 个可选技能）"
        links = "".join("✓" if (d / s["name"]).is_symlink() else "·" for d in ctx.link_dirs)
        print(f"{head}  链接 {links}")
    print("链接两位依次是 ~/.agents/skills、~/.claude/skills")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="管理 ~/skills 下的 yan- 技能。")
    p.add_argument("--root", default=os.environ.get("YAN_SKILLS_ROOT") or str(Path.home() / "skills"), help="yan- 技能目录，默认 ~/skills")
    p.add_argument("--home", default=str(Path.home()), help="宿主目录，默认取当前用户的家目录（测试时用）")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_ in (("check", "核对扩展依赖的上游文件、锚点、导出和版本，以及链接与清单"), ("sync", "重建各宿主目录的链接，更新指令文件里的扩展清单")):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("names", nargs="*", help="只处理这些技能；不写就处理全部")
        if name == "check":
            sp.add_argument("--json", action="store_true", help="输出 JSON")
        else:
            sp.add_argument("--dry-run", action="store_true", help="只说会做什么")
            sp.add_argument("--force", action="store_true", help="把指向别处的同名链接改回来")
    sp = sub.add_parser("new", help="按模板新建一个扩展技能")
    sp.add_argument("upstream", help="被扩展的上游技能名")
    sp.add_argument("--name", help=f"新技能名，默认 {PREFIX}<上游名>")
    sp = sub.add_parser("copy", help="复制一份上游文件进扩展并登记（能包装就别复制）")
    sp.add_argument("name", help="扩展技能名")
    sp.add_argument("src", help="上游文件相对路径")
    sp.add_argument("--to", help="扩展内的相对路径，默认与上游相对路径相同")
    sub.add_parser("list", help="列出 yan- 技能")
    sp = sub.add_parser("health", help="只读汇总技能评测 CSV")
    sp.add_argument("csv", help="本轮评测记录")
    sp.add_argument("--baseline", help="同题基线 CSV")
    args = p.parse_args(argv)
    if args.cmd == "health":
        from health import report
        try:
            print(json.dumps(report(args.csv, args.baseline), ensure_ascii=False, indent=2))
        except (ValueError, OSError) as exc:
            sp.error(str(exc))
        return 0
    ctx = Ctx(Path(args.root).expanduser(), Path(args.home).expanduser())
    return {"check": cmd_check, "sync": cmd_sync, "new": cmd_new, "copy": cmd_copy, "list": cmd_list}[args.cmd](ctx, args)


if __name__ == "__main__":
    sys.exit(main())

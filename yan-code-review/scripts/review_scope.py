#!/usr/bin/env python3
"""采集一次 Git 范围，统一统计、分组、扫描和复核。只向 stdout 写 JSON。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import sweeps
from review_report import finish

OIL = runpy.run_path(str(Path.home() / ".agents/skills/oil-code-review/scripts/review_helper.py"))
RULE_NAMES = {"AGENTS.md", "CLAUDE.md", "REVIEW.md", "DESIGN.md", "CONTRIBUTING.md",
              "CODING_STANDARDS.md", ".editorconfig", "pyproject.toml", "ruff.toml",
              ".golangci.yml", "biome.json"}
DIFF = ["diff", "--no-ext-diff", "--no-textconv", "--no-color", "--find-renames",
        "--src-prefix=a/", "--dst-prefix=b/", "--ignore-submodules=none"]


def digest(value):
    return hashlib.sha256(value).hexdigest()


class Repository:
    def __init__(self, path):
        self.root = Path(path).resolve()
        if self.git("rev-parse", "--show-prefix").strip():
            raise ValueError("--repo 需要指向仓库根目录")
        self.identity = digest(os.fsencode(self.root))

    def git(self, *args, cwd=None, env=None):
        return subprocess.run(["git", "--no-pager", "--no-optional-locks", "-c", "core.quotePath=false",
                               "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
                               *args], cwd=cwd or self.root, env=env,
                              input=b"", stdout=subprocess.PIPE, check=True).stdout

    def resolve(self, ref):
        return self.git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()

    def select(self, args):
        # 显式模式绝不回退。自动模式保留上游在干净工作区优先看分支的语义。
        if args.base:
            base, target = self.resolve(args.base), self.resolve(args.to)
            start = self.git("merge-base", base, target).decode().strip()
            return "range", start, target, base
        if args.commit:
            return self.commit(self.resolve(args.commit))
        heads = self.git("rev-parse", "--revs-only", "HEAD").decode().strip()
        start = heads or self.empty_tree()
        if args.staged:
            return "staged", start, "index", None
        if not (args.workspace or not heads or self.git(*DIFF, "--name-only", "-z", start, "--")
                or self.untracked()):
            if self.git(*DIFF, "--cached", "--name-only", "-z", start, "--"):
                return "staged", start, "index", None
            for branch in ("main", "master"):
                oid = self.git("rev-parse", "--revs-only", "refs/heads/" + branch).decode().strip()
                if oid and self.git("rev-list", "-1", oid + ".." + heads):
                    common = self.git("merge-base", oid, heads).decode().strip()
                    return "range", common, heads, oid
            return self.commit(heads)
        return "workspace", start, "worktree", None

    def commit(self, oid):
        # 从原始对象读父提交，浅克隆缺父对象时让 Git 明确失败。
        parents = self.git("cat-file", "commit", oid).split(b"\n\n", 1)[0].splitlines()
        parent = next((p[7:].decode() for p in parents if p.startswith(b"parent ")), None)
        return "commit", parent or self.empty_tree(), oid, None

    def empty_tree(self):
        return self.git("hash-object", "-t", "tree", "--stdin").decode().strip()

    def untracked(self):
        return self.git("ls-files", "--others", "--exclude-standard", "-z").decode().split("\0")[:-1]

    def read(self, ref, path):
        if ref == "worktree":
            file = self.root / path
            if file.is_symlink():
                return os.fsencode(os.readlink(file))
            if not file.is_file() or not file.resolve().is_relative_to(self.root):
                raise ValueError("无法读取普通文件 " + path)
            return file.read_bytes()
        return self.git("cat-file", "blob", ("" if ref == "index" else ref) + ":" + path)

    def rules(self, ref, paths):
        dirs = {d for p in paths for d in Path(p).parents}
        if ref == "worktree":
            names = {str(f.relative_to(self.root)) for d in dirs
                     if (self.root / d).is_dir() and (self.root / d).resolve().is_relative_to(self.root)
                     for f in (self.root / d).iterdir() if not f.is_symlink() and f.is_file()}
        else:
            names = (self.git("ls-files", "-z") if ref == "index"
                     else self.git("ls-tree", "-r", "--name-only", "-z", ref)).decode().split("\0")[:-1]
        return {p: self.read(ref, p) for p in sorted(names) if Path(p).parent in dirs and
                (Path(p).name in RULE_NAMES or Path(p).name.startswith((".eslintrc", "eslint.config.")))}


def profile_from(rules):
    # 只给上游解析器目标版本的规范，避免 PR 误用当前分支的约定。
    with tempfile.TemporaryDirectory() as tmp:
        for name in OIL["DEV_PROFILE_FILES"]:
            if name in rules:
                (Path(tmp) / name).write_bytes(rules[name])
        return OIL["_load_dev_profile"](Path(tmp)) or {}


def group_files(files, entries):
    """用实现/测试同名、共同改动的标识符找相关文件。提示分批，不复制覆盖项。"""
    by_name = defaultdict(list)
    for f in files:
        if f["local_only"] or f.get("excluded"):
            continue
        path = Path(f["path"])
        stem = re.sub(r"^test_|(?:[._](?:test|spec)|Test)$", "", path.stem)
        by_name["file:" + stem].append(f["item"])
        words = {word for _, text, added in entries.get(f["path"], ()) if added
                 for word in re.findall(r"\b[A-Za-z_]\w{5,}\b", text)
                 if "_" in word or any(c.isupper() for c in word)}
        for word in sorted(words):
            by_name["symbol:" + word].append(f["item"])
    owners = {f["item"]: f["item"] for f in files}

    def owner(n):
        while owners[n] != n:
            n = owners[n]
        return n

    for ids in by_name.values():
        if 2 <= len(ids) <= 10:
            for n in ids[1:]:
                owners[owner(n)] = owner(ids[0])
    groups = defaultdict(list)
    for n in owners:
        groups[owner(n)].append(n)
    return [ids[i:i + 10] for ids in groups.values() for i in range(0, len(ids), 10)]


def collect(repo, args):
    mode, start, target, base = repo.select(args)
    refs = {"workspace": [start], "staged": ["--cached", start]}.get(mode, [start, target])
    with tempfile.TemporaryDirectory() as tmp:
        # 旧版 Git 会用当前工作树的 .gitattributes 解释其他提交的 diff。
        opts = {}
        if target != "worktree":
            gitdir = os.fsdecode(repo.git("rev-parse", "--absolute-git-dir").rstrip(b"\n"))
            env = dict(os.environ, GIT_DIR=gitdir, GIT_WORK_TREE=tmp)
            opts = dict(cwd=tmp, env=env)
            if target != "index":
                env["GIT_INDEX_FILE"] = str(Path(tmp) / "index")
                repo.git("-c", "core.splitIndex=false", "read-tree", target, **opts)

        def diff(*options):
            return repo.git(*DIFF, *options, *refs, "--", **opts)

        status = OIL["_parse_name_status_z"](diff("--name-status", "-z").decode())
        stats = OIL["_parse_numstat_z"](diff("--numstat", "-z").decode())
        patch = diff("--unified=3")
        raw = diff("--raw", "--no-abbrev", "-z").split(b"\0")
        modes = iter(raw[:-1])
        for head in modes:
            before, after, old_id, new_id, code = head.split()
            name = next(modes)
            if code[:1] in (b"R", b"C"):
                name = next(modes)
            if b"160000" in (before[1:], after):
                status[name.decode()]["gitlink"] = [old_id.decode(), new_id.decode()]
    entries = sweeps.parse_diff(patch.decode(errors="replace"))
    changes = [dict(path=p, **info, **stats[p]) for p, info in status.items()]
    if mode == "workspace":
        changes.extend(dict(path=p, status="untracked", deleted=0) for p in repo.untracked())
    paths = {p for f in changes for p in (f["path"], f.get("old_path")) if p}
    rules = repo.rules(target, paths)
    profile = profile_from(rules)
    limit, new_limit = OIL["_resolve_file_limits"](profile)
    fingerprint = hashlib.sha256(patch)
    items = {}
    for n, f in enumerate(changes, 1):
        path = f["path"]
        names = {path, f.get("old_path", path)}
        f["item"] = n
        f["local_only"] = any(sweeps.LOCAL_ONLY.search(p) for p in names)
        f["rules"] = [r for r in rules if any(Path(r).parent in Path(p).parents for p in names)]
        flags = f["flags"] = []
        for key in ("high_risk", "do_not_edit", "heavy_build"):
            if any(OIL["_matches_any"](p, profile.get(key, [])) for p in names):
                flags.append(OIL["DEV_PROFILE_LABELS"][key] + ("目录" if key != "heavy_build" else ""))
        if args.allow and not any(OIL["_matches_any"](p, args.allow) for p in names):
            flags.append("超出方案允许范围")
        if f["status"] == "deleted":
            continue
        items[path] = n
        if "gitlink" in f:
            flags.append("子模块指针")
            continue
        data = repo.read(target, path)
        fingerprint.update(hashlib.sha256(data).digest())
        if f["status"] == "untracked":
            f["binary"] = b"\0" in data[:8000]
            lines = [] if f["binary"] or not data else data.decode(errors="replace").removesuffix("\n").split("\n")
            f["added"] = len(lines)
            entries[path] = [(i, line, True) for i, line in enumerate(lines, 1)]
        if f["binary"] or sweeps.SKIP_RE.search(path):
            if not flags and not f["local_only"]:
                f["excluded"] = "二进制" if f["binary"] else "生成、第三方、锁文件或资源"
            continue
        if sum(added for _, _, added in entries.get(path, [])) != f["added"]:
            raise ValueError("新增行与扫描输入不一致 " + path)
        ext = Path(path).suffix.lower()
        if ext and ext not in OIL["DATA_OR_DOC_EXTS"]:
            size = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
            new = f["status"] in ("added", "untracked")
            if (new and size > new_limit) or (not new and size > limit and
                    f["added"] - f["deleted"] > OIL["GROWTH_NET_LINES_THRESHOLD"]):
                flags.append("文件膨胀")
    _, added, hits = sweeps.scan(entries)
    for h in hits:
        del h["code"]
        h["item"] = items[h["path"]]
        if h["id"] == "hardcoded-secret":
            changes[h["item"] - 1]["local_only"] = True
    result = dict(repo=repo.identity, mode=mode, start=start, target=target, base=base,
                  files=changes, groups=group_files(changes, entries), hits=hits,
                  added=sum(f["added"] for f in changes), deleted=sum(f["deleted"] for f in changes),
                  scanned_lines=added, profile=profile.get("source"))
    for content in rules.values():
        fingerprint.update(hashlib.sha256(content).digest())
    fingerprint.update(json.dumps(result, sort_keys=True).encode())
    result["scope"] = fingerprint.hexdigest()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", default=".")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--workspace", action="store_true")
    mode.add_argument("--staged", action="store_true")
    mode.add_argument("--commit")
    mode.add_argument("--base")
    p.add_argument("--to")
    p.add_argument("--allow", action="append")
    p.add_argument("--check", type=Path)
    p.add_argument("--previous", type=Path)
    args = p.parse_args()
    if args.to and not args.base or args.previous and not args.check:
        p.error("--to 需要 --base，--previous 需要 --check")
    args.to = args.to or "HEAD"
    repo = Repository(args.repo)
    data = collect(repo, args)
    if args.check:
        check = json.load(sys.stdin) if args.check == Path("-") else json.loads(args.check.read_text(encoding="utf-8"))
        previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
        data = finish(repo, data, check, previous)
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

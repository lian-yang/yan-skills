"""核对本轮证据和跨轮根因。只输出定位信息，锚点和复验说明不进入历史文件。"""
from __future__ import annotations

import re

LEVELS = ("Must Fix", "Should Fix", "Nit")


def locate(repo, scope, file, finding):
    path = file["path"]
    side = finding.get("side", "old" if file["status"] == "deleted" else "new")
    if side not in ("old", "new"):
        raise ValueError("side 只接受 old 或 new")
    if (side == "old" and file["status"] in ("added", "untracked")) or (
            side == "new" and file["status"] == "deleted"):
        raise ValueError("问题所在版本与文件状态不符")
    anchor = finding["anchor"].strip()
    if not anchor:
        raise ValueError("需要非空的单行锚点")
    source = file.get("old_path", path) if side == "old" else path
    ref = scope["start" if side == "old" else "target"]
    if "gitlink" in file:
        lines = [file["gitlink"][int(side == "new")]]
    else:
        lines = repo.read(ref, source).decode(errors="replace").split("\n")
    matches = [i for i, line in enumerate(lines, 1) if anchor in line]
    n = finding["line"]
    if type(n) is not int or n < 1:
        raise ValueError("行号必须是正整数")
    if n not in matches:
        if len(matches) != 1:
            return None
        n = matches[0]
    return dict(path=path, side=side, line=n, item=file["item"])


def finish(repo, scope, check, previous):
    stale = check["scope"] != scope["scope"]
    if stale:
        check = {"reviewed": []}
    files = {f["item"]: f for f in scope["files"]}
    required = {i for i, f in files.items() if "excluded" not in f}
    required.update(check.get("required", []))
    if not required <= files.keys():
        raise ValueError("补充必审项必须来自当前范围")
    reviewed = set(check["reviewed"])
    scanned = set(check.get("scanned", []))
    if (reviewed & scanned or not (reviewed | scanned) <= files.keys()
            or any(type(n) is not int for n in reviewed | scanned)):
        raise ValueError("覆盖记录必须使用本轮互斥的清单编号")
    missing = sorted(required - reviewed)
    pending = {n: check.get("reasons", {}).get(str(n), "仅扫描" if n in scanned else "未回报")
               for n in missing}
    coverage = dict(total=len(files), required=len(required), reviewed=sorted(reviewed),
                    excluded=sorted(files.keys() - required - reviewed - scanned), scanned=sorted(scanned),
                    pending=pending, rate=len(required & reviewed) / len(required) if required else None)
    found, unlocated = {}, {}
    for candidate in check.get("findings", []):
        root = candidate["root"]
        if not re.fullmatch(r"[\w.-]{1,80}", root):
            raise ValueError("root 需要脱敏的根因编号")
        severity = candidate["severity"]
        if severity not in LEVELS:
            raise ValueError("未知严重度")
        item = candidate["item"]
        if type(item) is not int or item not in reviewed:
            raise ValueError("定位前先核实对应文件并记入 reviewed")
        location = locate(repo, scope, files[item], candidate)
        if location is None:
            unlocated.setdefault(root, set()).add(files[item]["path"])
            continue
        if root not in found:
            found[root] = dict(root=root, severity=severity, **location, related=[])
        entry = found[root]
        if LEVELS.index(severity) < LEVELS.index(entry["severity"]):
            entry["severity"] = severity
        distinct = any(location[k] != entry[k] for k in ("item", "line", "side"))
        if distinct and location not in entry["related"]:
            entry["related"].append(location)

    history, outstanding = compare(scope, previous, files, reviewed, found, unlocated, check.get("resolved", {}))
    if any(f["severity"] == "Must Fix" for f in found.values()):
        verdict = "NEEDS_CHANGES"
    elif stale or missing or not files or any(f["blocking"] for f in outstanding):
        verdict = "INCOMPLETE"
    else:
        verdict = "PASS"
    report = dict(repo=scope["repo"], scope=scope["scope"], verdict=verdict, coverage=coverage,
                  findings=list(found.values()), unlocated=sorted(unlocated), history=history, outstanding=outstanding)
    if stale:
        report["reason"] = "范围已变，重新采集并复审"
    return report


def compare(scope, previous, files, reviewed, found, unlocated, resolved):
    # 一个根因的多个位置可以分轮复核。未覆盖的位置保留至下一轮。
    old = {}
    if previous is not None:
        if previous["repo"] != scope["repo"]:
            raise ValueError("上轮报告属于其他仓库")
        for f in previous["findings"] + previous["outstanding"]:
            entry = old.setdefault(f["root"], {"paths": set(), "blocking": False})
            if "paths" in f:
                entry["paths"].update(f["paths"])
                entry["blocking"] |= f["blocking"]
            else:
                entry["paths"].update(loc["path"] for loc in [f, *f["related"]])
                entry["blocking"] |= f["severity"] == "Must Fix"
    if not resolved.keys() <= old.keys() - found.keys() - unlocated.keys():
        raise ValueError("只能关闭已知且本轮不再成立的问题")
    renames = {f["old_path"]: f["path"] for f in files.values() if f["status"] == "renamed"}
    # 同名删除与重建都审完，才算复验过这个路径。
    reviewed_paths = {files[n]["path"] for n in reviewed} - {
        f["path"] for n, f in files.items() if n not in reviewed
    }
    outstanding = []
    for root in sorted(old.keys() | unlocated.keys()):
        last = old.get(root, {"paths": set(), "blocking": False})
        paths = {renames.get(p, p) for p in last["paths"]}
        if root in resolved:
            evidence = resolved[root]
            if not isinstance(evidence, str) or not evidence.strip():
                raise ValueError("需要原触发路径的复验说明")
            if not paths <= reviewed_paths:
                raise ValueError("本轮未覆盖旧问题的位置，不能关闭")
            continue
        if root in found:
            paths -= reviewed_paths
        paths.update(unlocated.get(root, ()))
        if paths:
            outstanding.append(dict(root=root, paths=sorted(paths), blocking=last["blocking"] or root in unlocated))
    history = dict(new=sorted(found.keys() - old.keys()), persisting=sorted(found.keys() & old.keys()),
                   resolved=sorted(resolved), not_reviewed=[f["root"] for f in outstanding])
    return history, outstanding

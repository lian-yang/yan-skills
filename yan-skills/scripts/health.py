"""按评测批次汇总人工核验的 CSV，不读取会话目录。"""
from collections import Counter, defaultdict, namedtuple
import hashlib
import csv
from statistics import median

Session = namedtuple("Session", "case route task conflict total cached uncached output cause calls")
FIELDS = ("目标", "题型", "独立会话ID", "路由核验", "输入Token", "其中缓存输入", "输出Token")
VERDICTS = {"通过": True, "未命中": False, "失败": False, "未知": None, "": None}


def read_batch(path, seen):
    groups = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = set(FIELDS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError("缺少列 " + "、".join(sorted(missing)))
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"第 {reader.line_num} 行列数与表头不符")
            sid = row["独立会话ID"].strip()
            if not sid or sid in seen:
                raise ValueError(f"第 {reader.line_num} 行会话 ID 缺失或重复")
            seen.add(sid)
            skill, phase = row["目标"], row["题型"]
            if not skill or not phase:
                raise ValueError("目标与题型不能为空")
            version = row.get("版本") or phase[:-1] or "首轮"
            letter = phase[-1]
            if letter not in ("N", "V", "X", "E", "C"):
                raise ValueError("未知题型 " + phase)
            inp, cache, out = (int(row[k]) for k in FIELDS[-3:])
            if not 0 <= cache <= inp or out < 0:
                raise ValueError("Token 计数不合法")
            labels = [row["路由核验"], row.get("任务核验", ""), row.get("冲突", "")]
            if any(x not in VERDICTS for x in labels[:2]) or labels[2] not in ("有", "无", "未知", ""):
                raise ValueError(f"第 {reader.line_num} 行核验标记不合法")
            conflict = labels[2] == "有" if labels[2] in ("有", "无") else None
            cause = row.get("失败归因", "")
            if cause and (cause not in ("任务", "工具", "证据", "结论") or VERDICTS[labels[1]] is not False):
                raise ValueError(f"第 {reader.line_num} 行仅任务失败可标一个归因（任务、工具、证据、结论）")
            calls = row.get("工具调用数", "")
            if calls and not calls.isdecimal():
                raise ValueError(f"第 {reader.line_num} 行工具调用数须为非负整数")
            case = row.get("场景ID") or row.get("原题") or ""
            groups[version, skill, letter].append(Session(
                case, VERDICTS[labels[0]], VERDICTS[labels[1]], conflict,
                inp, cache, inp - cache, out, cause, int(calls) if calls else None,
            ))
    return groups


def rate(rows, field):
    values = [value for r in rows if (value := getattr(r, field)) is not None]
    return sum(values), len(values)


def summary(rows):
    def fraction(field):
        yes, n = rate(rows, field)
        return f"{yes}/{n}" if n else "未知"
    causes = Counter(r.cause or "未标注" for r in rows if r.task is False)
    calls = [r.calls for r in rows if r.calls is not None]
    return dict(失败归因=dict(causes),
                工具调用=dict(已标注=len(calls), 中位数=median(calls) if calls else "未知"),
                会话=len(rows), 路由通过=fraction("route"), 任务通过=fraction("task"), 冲突=fraction("conflict"),
                总输入=sum(r.total for r in rows), 缓存输入=sum(r.cached for r in rows),
                未缓存输入=sum(r.uncached for r in rows), 未缓存输入中位数=median(r.uncached for r in rows),
                输出=sum(r.output for r in rows))


def compare(old, new):
    # 同题同次数才比较，避免新增难题或旧题缺测改变结论。
    def cases(batch):
        result = defaultdict(list)
        for (_, skill, kind), rows in batch.items():
            for row in rows:
                result[skill, kind, row.case].append(row)
        return result
    left, right = cases(old), cases(new)
    compared, changes = 0, []
    excluded, missing = [], []
    for key in sorted(left.keys() | right.keys()):
        a, b = left[key], right[key]
        skill, kind, case = key
        identity = dict(目标=skill, 题型=kind)
        if case:
            identity["场景摘要"] = hashlib.sha256(case.encode()).hexdigest()[:12]
        if not case or len(a) != len(b):
            if not case:
                reason = "缺场景"
            elif not a or not b:
                reason = "仅基线" if a else "仅本轮"
            else:
                reason = "次数不同"
            excluded.append(dict(identity, 原因=reason, 基线=len(a), 本轮=len(b)))
            continue
        compared += len(a)
        flags, gaps = [], []
        for field, label in (("route", "路由"), ("task", "任务"), ("conflict", "冲突")):
            x, n = rate(a, field)
            y, m = rate(b, field)
            if n != len(a) or m != len(b):
                gaps.append(label)
            elif (y > x if field == "conflict" else y < x):
                flags.append(f"{label} {x}/{n} → {y}/{m}")
        if gaps:
            missing.append(dict(identity, 缺失项=gaps))
        before, after = (median(row.uncached for row in sample) for sample in (a, b))
        if after > before:
            flags.append(f"未缓存输入中位数 {before} → {after}")
        if flags:
            changes.append(dict(identity, 变化=flags))
    return dict(可比会话对=compared, 排除=excluded, 缺标=missing, 待复核=changes)


def totals_by_type(data):
    totals = defaultdict(list)
    for (version, _, kind), rows in data.items():
        totals[version, kind].extend(rows)
    return [dict(版本=v, 题型=k, **summary(rows)) for (v, k), rows in sorted(totals.items())]


def report(path, baseline=None):
    seen = set()
    data = read_batch(path, seen)
    result = dict(会话数=len(seen), 汇总=totals_by_type(data),
                  分组=[dict(版本=v, 目标=s, 题型=k, **summary(rows))
                      for (v, s, k), rows in sorted(data.items())])
    if baseline:
        old = read_batch(baseline, seen)
        if any(len({v for v, _, _ in group}) != 1 for group in (old, data)):
            raise ValueError("对照两侧各需一个版本")
        result["基线会话数"] = len(seen) - result["会话数"]
        result["基线汇总"] = totals_by_type(old)
        result["对照"] = compare(old, data)
    return result

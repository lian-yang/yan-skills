#!/usr/bin/env python3
"""按人工对照根因后的逐题标注评分，不访问模型、仓库或历史会话。"""
import argparse
import json
from pathlib import Path

KEY = Path(__file__).resolve().parents[1] / "tests/benchmark/expected.json"


def score(rows):
    expected = json.loads(KEY.read_text(encoding="utf-8"))
    if not rows.keys() <= expected.keys():
        raise ValueError("存在未知题号")
    correct = located = reported = completed = impact = clean = 0
    missed = []
    for case, key in expected.items():
        if case not in rows:
            missed.append(case)
            continue
        answer = rows[case]
        completed += 1
        found = answer["findings"]
        reported += len(found)
        if "root" in key:
            match = next((f for f in found if f["root"] == key["root"] and f["severity"] == "Must Fix"), None)
            if match:
                correct += 1
                located += match["line"] == key["line"]
            else:
                missed.append(case)
        else:
            clean += not found
        if "impact" in key:
            impact += answer.get("impact") == key["impact"]
    return dict(total=len(expected), completed=completed, missed=missed,
                must_fix_recall=correct / sum("root" in k for k in expected.values()),
                false_discovery_rate=(reported - correct) / reported if reported else None,
                correct_location_rate=located / correct if correct else None,
                omitted_rate=1 - completed / len(expected), clean=clean, impact=impact,
                usage={name: sum(row[name] for row in rows.values())
                       if rows and all(name in row for row in rows.values()) else None
                       for name in ("seconds", "input_tokens", "output_tokens")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args()
    print(json.dumps(score(json.loads(args.answers.read_text(encoding="utf-8"))), indent=2))

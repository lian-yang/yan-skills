"""以基期权重分解两期成功率变化。输入为互斥分组的成功数和总数。"""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path


COLUMNS = ["segment", "before_num", "before_den", "after_num", "after_den"]


def read_counts(path: Path) -> dict:
    groups = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        if next(reader, None) != COLUMNS:
            raise ValueError("CSV 表头应为 " + ",".join(COLUMNS))
        for row in reader:
            if len(row) != len(COLUMNS) or any(not cell.strip() for cell in row):
                raise ValueError(f"第 {reader.line_num} 行数据不完整，未知值不能按零计算")
            key = row[0].strip()
            if key in groups:
                raise ValueError(f"第 {reader.line_num} 行分组重复，请先核对粒度和去重键")
            if not all(cell.strip().isdecimal() for cell in row[1:]):
                raise ValueError(f"第 {reader.line_num} 行需要非负整数计数")
            a, n, b, m = map(int, row[1:])
            if a > n or b > m or n + m == 0:
                raise ValueError(f"第 {reader.line_num} 行成功数超过总数或两期均无样本")
            groups[key] = (a, n, b, m)
    return groups


def decompose(groups: dict) -> dict:
    old_total = sum(row[1] for row in groups.values())
    new_total = sum(row[3] for row in groups.values())
    if not old_total or not new_total:
        raise ValueError("两期总分母都必须大于零")
    old = Fraction(sum(row[0] for row in groups.values()), old_total)
    new = Fraction(sum(row[2] for row in groups.values()), new_total)
    effects = dict.fromkeys(("within_pp", "mix_pp", "entry_pp", "exit_pp"), Fraction(0))
    details = []
    for key, (a, n, b, m) in groups.items():
        change = Fraction(b, new_total) - Fraction(a, old_total)
        if not n:
            parts = {"entry_pp": change}
        elif not m:
            parts = {"exit_pp": change}
        else:
            within = Fraction(n, old_total) * (Fraction(b, m) - Fraction(a, n))
            parts = {"within_pp": within, "mix_pp": change - within}
        for label, value in parts.items():
            effects[label] += value
        details.append({"segment": key, "change_pp": float(100 * change),
                        **{label: float(100 * value) for label, value in parts.items()}})
    # 每个组的贡献按两期全体分母计算，新增与退出组不虚构另一期的组内率。
    assert sum(effects.values()) == new - old
    return {
        "before_den": old_total, "after_den": new_total,
        "before_pct": float(100 * old), "after_pct": float(100 * new),
        "change_pp": float(100 * (new - old)),
        **{label: float(100 * value) for label, value in effects.items()},
        "segments": sorted(details, key=lambda item: -abs(item["change_pp"])),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="UTF-8 文件，字段为 " + ",".join(COLUMNS))
    args = parser.parse_args()
    try:
        result = decompose(read_counts(args.csv))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

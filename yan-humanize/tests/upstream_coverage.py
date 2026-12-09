#!/usr/bin/env python3
"""核对 scan.py 的规则没有和上游重叠：python3 tests/upstream_coverage.py

拿每条规则「该报」的片段，去跑三个已装的上游脚本（lieflat 的 detect.py、write 的 check.py、
oil-tone 的 tone_lint.py），列出各自报没报。预期是一格都不亮：哪一格亮了，说明上游已经能查出这条写法，
按 yan-skills 的规矩应删掉 scan.py 里重叠的那条。
片段后面垫一段中性的文字，是为了过 detect.py 的 500 字下限。英文片段垫英文，并让 check.py 走英文规则
（它默认按汉字占比选规则，垫了中文就查不到英文写法）；detect.py 和 tone_lint.py 只有中文规则，对英文片段记「不适用」。没装上游时直接跳过。
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_scan import CASES  # noqa: E402

HOME = os.path.expanduser("~")
UPSTREAM = [
    ("detect.py", os.path.join(HOME, ".agents/skills/lieflat-less-ai-tone/scripts/detect.py"), ["--json"]),
    ("check.py", os.path.join(HOME, ".agents/skills/write/scripts/check.py"), []),
    ("tone_lint.py", os.path.join(HOME, ".agents/skills/oil-tone/scripts/tone_lint.py"), []),
]
PADDING = ("今天下午三点，仓库的同事把第二批货装上了车。司机老周先绕到城东的仓库取了防潮垫，"
           "再沿环城路开往港口。这一批一共三十八箱，每箱都贴了防倾倒的标签。装卸口的卷帘门"
           "上周换过电机，开关比原先快了不少。单子上的收货人写的是海州的一家连锁超市，"
           "对接人姓陈，到货前两个小时会打电话。") * 4
EN_PADDING = ("The crew loaded the second batch onto the truck at three in the afternoon. The driver, Lao Zhou, "
              "picked up damp-proof mats at the east-side warehouse and took the ring road to the port. "
              "There were thirty-eight boxes, each with a tilt label. The roller door at the loading bay got a new "
              "motor last week and opens faster than before. The consignee is a supermarket chain in Haizhou, "
              "and the contact there calls two hours before arrival. ") * 4
HAN = re.compile(r"[一-鿿]")


def run(name, script, extra, path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        r = subprocess.run([sys.executable, script] + extra + [path], capture_output=True, text=True, env=env, cwd=tempfile.gettempdir())
    except OSError as e:
        return "跑不了：" + str(e)[:40]
    return r.stdout + r.stderr


def lines_reported(name, output, limit):
    """从上游输出里取出它点到的行号，只保留落在「该报」片段里的那些。"""
    nums = set()
    if name == "detect.py":
        import json
        try:
            data = json.loads(output)
        except ValueError:
            return None
        for hits in data.get("hits", {}).values():
            nums.update(h["line"] for h in hits)
    elif name == "check.py":
        nums.update(int(m) for m in re.findall(r"^\s+L(\d+):", output, flags=re.M))
    else:
        nums.update(int(m) for m in re.findall(r":(\d+): ", output))
    if nums is None:
        return None
    return sorted(n for n in nums if 1 <= n <= limit)


def main():
    missing = [name for name, path, _x in UPSTREAM if not os.path.exists(path)]
    if missing:
        print("没装上游脚本，跳过：" + "、".join(missing))
        return 0
    flagged = 0
    print("{:<22}{:<12}{:<12}{:<12}".format("规则", "detect.py", "check.py", "tone_lint.py"))
    for rid, bad, _good in CASES:
        english = not HAN.search(bad)
        body = bad.rstrip("\n") + "\n\n" + (EN_PADDING if english else PADDING) + "\n"
        limit = len(bad.rstrip("\n").splitlines())
        cells = []
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "片段.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(body)
            for name, script, extra in UPSTREAM:
                if english and name != "check.py":
                    cells.append("不适用")
                    continue
                got = lines_reported(name, run(name, script, ["--lang", "en"] if english else extra, path), limit)
                if got is None:
                    cells.append("读不出")
                elif got:
                    cells.append("第 " + ",".join(map(str, got)) + " 行")
                    flagged += 1
                else:
                    cells.append("—")
        print("{:<22}{:<12}{:<12}{:<12}".format(rid, *cells))
    print()
    print("{0} 个样例 × 3 个脚本：上游报了 {1} 格。{2}".format(
        len(CASES), flagged, "没有重叠。" if not flagged else "亮格的规则要从 scan.py 里删掉或收窄。"))
    return 1 if flagged else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""用隔离评测记录验证 health 命令。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts/yan.py"
HEADER = "目标,题型,独立会话ID,路由核验,输入Token,其中缓存输入,输出Token,原题,任务核验,冲突\n"


class HealthTest(unittest.TestCase):
    def run_health(self, rows, before=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "now.csv"
            path.write_text(HEADER + rows, encoding="utf-8-sig")
            cmd = [sys.executable, "-B", str(CLI), "health", str(path)]
            if before:
                baseline = path.with_name("before.csv")
                baseline.write_text(HEADER + before, encoding="utf-8")
                cmd.extend(["--baseline", str(baseline)])
            return subprocess.run(cmd, text=True, capture_output=True)

    def test_separate_negative_cases_and_missing_labels(self):
        result = self.run_health("yan-a,N,one,通过,100,80,3,私人原题,,\n"
                                 "yan-a,X,two,失败,50,10,4,私人反例,,\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("私人", result.stdout)
        positive, negative = json.loads(result.stdout)["分组"]
        self.assertEqual((positive["未缓存输入中位数"], positive["任务通过"], positive["冲突"]),
                         (20, "未知", "未知"))
        self.assertEqual(negative["路由通过"], "0/1")

    def test_regression_on_same_question_only(self):
        result = self.run_health("yan-a,N,new,通过,90,70,3,同题,失败,有\n"
                                 "yan-a,N,extra,失败,33,0,4,新增,失败,无\n",
                                 "yan-a,N,old,通过,100,90,3,同题,通过,无\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["基线汇总"][0]["未缓存输入"], 10)
        self.assertEqual((report["汇总"][0]["未缓存输入"], report["汇总"][0]["输出"]), (53, 7))
        comparison = report["对照"]
        self.assertEqual(comparison["可比会话对"], 1)
        self.assertEqual(comparison["待复核"][0]["变化"],
                         ["任务 1/1 → 0/1", "冲突 0/1 → 1/1", "未缓存输入中位数 10 → 20"])

    def test_reject_duplicate_session(self):
        row = "yan-a,N,same,通过,90,70,3,同题,通过,无\n"
        result = self.run_health(row, row)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("重复", result.stderr)

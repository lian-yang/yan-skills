"""从命令行验证分解结果和缺失数据的处理。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable, str(ROOT / "scripts/rate_change.py")]
EXAMPLE = ROOT / "examples/channels.csv"


class RateChangeTest(unittest.TestCase):
    def test_both_groups_improve_while_overall_rate_falls(self) -> None:
        result = json.loads(subprocess.check_output([*COMMAND, str(EXAMPLE)]))
        self.assertEqual((result["before_pct"], result["after_pct"]), (8.4, 4.6))
        self.assertEqual((result["within_pp"], result["mix_pp"]), (1.0, -4.8))
        self.assertEqual(result["change_pp"], -3.8)
        # 两组率增幅相同，改用本期权重也会得到相同总量，须核对分组贡献。
        self.assertEqual({r["segment"]: r["within_pp"] for r in result["segments"]},
                         {"A": 0.8, "B": 0.2})

    def test_missing_observation_is_not_a_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.csv"
            path.write_text(EXAMPLE.read_text(encoding="utf-8").replace("24,800", ",800"), encoding="utf-8")
            result = subprocess.run([*COMMAND, str(path)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("未知值", result.stderr)

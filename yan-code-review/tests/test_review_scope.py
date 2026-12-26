"""在独立的临时仓库中验证入口与结论，不改宿主项目。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "review_scope.py"


class Review(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "core.hooksPath", "/dev/null")
        self.write("a.py", "value = 1")
        self.commit()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", *args], cwd=self.repo, check=True)

    def write(self, name, text):
        (self.repo / name).write_text(text + "\n", encoding="utf-8")

    def commit(self):
        self.git("add", "--", ".")
        self.git("commit", "-qm", "本地测试")

    def review(self, *args, check=None, previous=None):
        cmd = [sys.executable, "-B", str(CLI), "--repo", str(self.repo), *args]
        for opt, data in (("--check", check), ("--previous", previous)):
            if data is not None:
                file = self.root / opt
                file.write_text(json.dumps(data))
                cmd.extend([opt, str(file)])
        return json.loads(subprocess.check_output(cmd))

    def test_clean_main_scans_the_selected_commit(self):
        self.write("cfg.py", 'password = "correct-horse-battery"')
        self.commit()
        r = self.review()
        self.assertEqual((r["mode"], r["files"][0]["path"], r["hits"][0]["id"]),
                         ("commit", "cfg.py", "hardcoded-secret"))
        self.assertNotIn("correct-horse-battery", str(r))
        self.assertTrue(r["files"][0]["local_only"])
        self.assertTrue(r["hits"][0]["priority"])

    def test_delete_then_recreate_requires_both_reviews(self):
        self.git("rm", "-q", "--cached", "a.py")
        self.write("a.py", "breakpoint()")
        r = self.review()
        self.assertEqual([f["status"] for f in r["files"]], ["deleted", "untracked"])
        self.assertEqual(r["hits"][0]["item"], 2)
        check = {"scope": r["scope"], "reviewed": [1]}
        self.assertEqual(self.review(check=check)["verdict"], "INCOMPLETE")
        check["reviewed"].append(2)
        self.assertEqual(self.review(check=check)["verdict"], "PASS")

    def test_range_uses_merge_base_and_target_rules_without_local_edits(self):
        self.git("switch", "-qc", "feature")
        self.write("a.py", "breakpoint()")
        self.write("test_a.py", "import a")
        self.write("AGENTS.md", "## oil-dev\n- 高风险目录：`a.py`")
        self.commit()
        self.git("switch", "-q", "main")
        self.write("other.py", "breakpoint()")
        self.commit()
        self.write("untracked.py", "breakpoint()")
        self.write(".gitattributes", "*.py -diff")
        r = self.review("--base", "main", "--to", "feature")
        self.assertEqual([f["path"] for f in r["files"]], ["AGENTS.md", "a.py", "test_a.py"])
        self.assertEqual([h["path"] for h in r["hits"]], ["a.py"])
        self.assertIn("高风险目录", r["files"][1]["flags"])
        self.assertIn([2, 3], r["groups"])

    def test_workspace_drift_invalidates_evidence_but_index_is_stable(self):
        self.write("a.py", "breakpoint()")
        self.git("add", "a.py")
        old = self.review()
        staged = self.review("--staged")
        self.write("a.py", "value = 2")
        self.assertEqual(staged, self.review("--staged"))
        self.assertEqual(self.review(check={"scope": old["scope"], "reviewed": [1]})["verdict"], "INCOMPLETE")

    def test_anchor_and_history_need_fresh_evidence(self):
        self.write("a.py", "# moved\nbreakpoint()")
        r = self.review()
        finding = dict(item=1, root="debug", line=1, anchor="breakpoint()", severity="Must Fix")
        check = dict(scope=r["scope"], reviewed=[1], findings=[finding, finding])
        report = self.review(check=check)
        self.assertEqual(report["verdict"], "NEEDS_CHANGES")
        self.assertEqual([f["line"] for f in report["findings"]], [2])
        self.assertNotIn("breakpoint()", str(report))
        self.write("a.py", "value = 2")
        current = dict(scope=self.review()["scope"], reviewed=[1])
        pending = self.review(check=current, previous=report)
        self.assertEqual(pending["history"]["not_reviewed"], ["debug"])
        self.assertEqual(pending["verdict"], "INCOMPLETE")
        current["resolved"] = {"debug": "已核对原调用路径，调试调用已删除"}
        done = self.review(check=current, previous=pending)
        self.assertEqual((done["history"]["resolved"], done["verdict"]), (["debug"], "PASS"))

    def test_partial_recheck_cannot_downgrade_unreviewed_location(self):
        self.write("a.py", "breakpoint()")
        self.write("b.py", "breakpoint()")
        r = self.review()
        one = dict(item=1, root="debug", line=1, anchor="breakpoint()", severity="Nit")
        two = dict(one, item=2, severity="Must Fix")
        before = self.review(check=dict(scope=r["scope"], reviewed=[1, 2], findings=[one, two]))
        self.git("add", "--", "a.py")
        after = self.review("--staged", check=dict(scope=self.review("--staged")["scope"],
                            reviewed=[1], findings=[one]), previous=before)
        self.assertEqual(after["verdict"], "INCOMPLETE")
        self.assertEqual(after["outstanding"][0]["paths"], ["b.py"])

    def test_ambiguous_anchor_survives_scope_change(self):
        self.write("a.py", "breakpoint()\nbreakpoint()")
        finding = dict(item=1, root="debug", line=3, anchor="breakpoint()", severity="Must Fix")
        check = dict(scope=self.review()["scope"], reviewed=[1], findings=[finding])
        before = self.review(check=check)
        self.assertEqual(before["unlocated"], ["debug"])
        self.write("a.py", "value = 2")
        stale = self.review(check=check, previous=before)
        after = self.review(check=dict(scope=stale["scope"], reviewed=[1]), previous=stale)
        self.assertEqual(after["verdict"], "INCOMPLETE")

    def test_staged_only_content_is_not_a_clean_tree(self):
        self.write("a.py", "breakpoint()")
        self.git("add", "a.py")
        self.write("a.py", "value = 1")
        self.assertEqual(self.review()["mode"], "staged")

    def test_gitlink_is_a_required_pointer_change(self):
        oid = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo).decode().strip()
        self.git("update-index", "--add", "--cacheinfo", "160000," + oid + ",lib")
        r = self.review("--staged")
        self.assertEqual(r["files"][0]["gitlink"][1], oid)
        self.assertNotIn("excluded", r["files"][0])

class Evaluation(unittest.TestCase):
    def test_score_penalizes_misses_false_reports_and_wrong_lines(self):
        answers = {"R1": {"findings": [{"root": "wrong-range", "severity": "Must Fix", "line": 1}]},
                   "B3": {"findings": [{"root": "extra", "severity": "Nit", "line": 2}]}}
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "labels.json"
            file.write_text(json.dumps(answers))
            result = json.loads(subprocess.check_output(
                [sys.executable, "-B", str(CLI.with_name("score_review.py")), str(file)]))
        self.assertEqual(result["must_fix_recall"], 0.2)
        self.assertEqual(result["false_discovery_rate"], 0.5)
        self.assertEqual(result["correct_location_rate"], 0)
        self.assertAlmostEqual(result["omitted_rate"], 5 / 7)


if __name__ == "__main__":
    unittest.main()

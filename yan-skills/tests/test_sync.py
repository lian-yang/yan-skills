"""在临时家目录里通过真实 CLI 验收个人技能的链接和全局路由。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "yan-skills/scripts/yan.py"


class SyncTest(unittest.TestCase):
    def test_force_leaves_unmanaged_link_alone(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            root = home / "src"
            for name in ("yan-example", "vendor"):
                (root / name).mkdir(parents=True)
                (root / name / "SKILL.md").write_text(f"---\nname: {name}\n---\n")
            original = home / "original"
            original.mkdir()
            link = home / ".agents/skills/vendor"
            link.parent.mkdir(parents=True)
            link.symlink_to(original)
            subprocess.check_output([sys.executable, "-B", str(CLI), "--root", str(root),
                                     "--home", str(home), "sync", "--force"])
            self.assertEqual(link.resolve(), original)
            self.assertTrue((link.parent / "yan-example").is_symlink())

    def test_update_preserves_instruction_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            host = home / ".codex/AGENTS.md"
            host.parent.mkdir()
            shared = home / "shared.md"
            shared.write_text("原有内容\n", encoding="utf-8")
            host.symlink_to(shared)
            subprocess.check_output([sys.executable, "-B", str(CLI), "--root", str(ROOT),
                                     "--home", str(home), "sync", "yan-verify"])
            self.assertEqual(host.resolve(), shared)
            updated = shared.read_text(encoding="utf-8")
            self.assertTrue(updated.startswith("原有内容\n"))
            self.assertIn("yan-verify", updated)

    def test_scoped_sync_preserves_global_routes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            hosts = [home / host / "AGENTS.md" for host in (".codex", ".zcode")]
            original = ("保留开头\n<!-- yan-skills-recall:start -->\n旧清单\n"
                        "<!-- yan-skills-recall:end -->\n保留结尾\n")
            for host in hosts:
                host.parent.mkdir()
                host.write_text(original, encoding="utf-8")
                host.chmod(0o600)

            def sync(*args: str) -> None:
                subprocess.run([sys.executable, str(CLI), "--root", str(ROOT),
                                "--home", str(home), "sync", *args],
                               check=True, stdout=subprocess.PIPE)

            sync("--dry-run")
            for host in hosts:
                self.assertEqual(host.read_text(encoding="utf-8"), original)
            links = [home / host / "skills" for host in (".agents", ".claude")]
            for directory in links:
                self.assertFalse(directory.exists())

            sync()
            for skill in ROOT.glob("yan-*/SKILL.md"):
                for directory in links:
                    link = directory / skill.parent.name
                    self.assertTrue(link.is_symlink())
                    self.assertEqual(link.resolve(), skill.parent)
            snapshots = [host.read_bytes() for host in hosts]
            sync("yan-verify")
            for host, snapshot in zip(hosts, snapshots):
                self.assertEqual(host.read_bytes(), snapshot)
                self.assertEqual(host.stat().st_mode & 0o777, 0o600)
                text = snapshot.decode("utf-8")
                self.assertTrue(text.startswith("保留开头\n"))
                self.assertTrue(text.endswith("保留结尾\n"))
                self.assertNotIn("旧清单", text)
                for file in ROOT.glob("yan-*/upstream.json"):
                    info = json.loads(file.read_text(encoding="utf-8"))
                    if "extends" in info:
                        route = f"| {info['extends']} | {file.parent.name} |"
                        if info.get("route_when"):
                            self.assertEqual(text.count(info["route_when"]), 1, file.parent.name)
                    elif info.get("recall"):
                        route = info["recall"]
                    else:
                        continue
                    self.assertEqual(text.count(route), 1, file.parent.name)

    def test_check_detects_recall_drift_only_in_managed_block(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            cli = [sys.executable, str(CLI), "--root", str(ROOT), "--home", str(home)]
            hosts = [home / host / "AGENTS.md" for host in (".codex", ".zcode")]
            recall = json.loads((ROOT / "yan-verify/upstream.json").read_text(encoding="utf-8"))["recall"]
            line = f"- {recall}\n"
            for path in hosts:
                path.parent.mkdir()
                path.write_text("", encoding="utf-8")
            subprocess.check_output([*cli, "sync", "yan-verify"])
            valid = hosts[0].read_text(encoding="utf-8")
            # 标记外的同名示例不能掩盖标记内的缺失。
            hosts[0].write_text(line + valid.replace(line, ""), encoding="utf-8")
            hosts[1].write_text(valid.replace(line, line * 2), encoding="utf-8")
            before = [path.read_bytes() for path in hosts]
            check = [*cli, "check", "yan-verify", "--json"]
            report = json.loads(subprocess.check_output(check))
            self.assertEqual(report["status"], "WARN")
            warnings = [r["message"] for r in report["skills"]["yan-verify"] if r["level"] == "WARN"]
            self.assertTrue(any(".codex" in msg and "缺失" in msg for msg in warnings))
            self.assertTrue(any(".zcode" in msg and "重复" in msg for msg in warnings))
            self.assertEqual(before, [path.read_bytes() for path in hosts])
            subprocess.check_output([*cli, "sync", "yan-verify"])
            self.assertEqual(json.loads(subprocess.check_output(check))["status"], "OK")

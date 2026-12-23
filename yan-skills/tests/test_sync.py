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
                    elif info.get("recall"):
                        route = info["recall"]
                    else:
                        continue
                    self.assertEqual(text.count(route), 1, file.parent.name)

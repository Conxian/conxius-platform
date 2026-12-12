"""Staged dwell validator tests."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/validate_staged_dwell.sh"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for relative, content in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


class StagedDwellTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.email", "test@example.com")
        _git(self.repo, "config", "user.name", "Test")
        _commit(self.repo, "base", {"README.md": "base\n"})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _merge(self, files: dict[str, str]) -> str:
        _git(self.repo, "checkout", "-q", "-b", "feature", "main")
        _commit(self.repo, "feature", files)
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "merge", "--no-ff", "feature", "-m", "merge feature")
        return _git(self.repo, "rev-parse", "HEAD")

    def _run(self, entry: str, hours: int, min_hours: int = 12) -> subprocess.CompletedProcess[str]:
        epoch = int(_git(self.repo, "show", "-s", "--format=%ct", entry))
        return subprocess.run(
            ["bash", str(SCRIPT), str(min_hours), entry, str(epoch + hours * 3600)],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

    def test_standard_soak(self) -> None:
        entry = self._merge({"src/app.py": "print(1)\n"})
        short = self._run(entry, 1)
        self.assertEqual(short.returncode, 0)
        self.assertIn("eligible=false", short.stdout)
        self.assertIn("risk=standard", short.stdout)
        self.assertIn("eligible=true", self._run(entry, 13).stdout)

    def test_floor_rejects_below_12(self) -> None:
        entry = self._merge({"src/app.py": "print(1)\n"})
        result = self._run(entry, 13, min_hours=0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("at least 12", result.stderr)

    def test_workflow_change_requires_24h(self) -> None:
        entry = self._merge({".github/workflows/ci.yml": "name: x\n"})
        thirteen = self._run(entry, 13)
        self.assertIn("eligible=false", thirteen.stdout)
        self.assertIn("risk=high", thirteen.stdout)
        self.assertIn("eligible=true", self._run(entry, 25).stdout)

    def test_contract_change_requires_48h(self) -> None:
        entry = self._merge({"contracts/x.sol": "contract X {}\n"})
        twenty_five = self._run(entry, 25)
        self.assertIn("eligible=false", twenty_five.stdout)
        self.assertIn("risk=critical", twenty_five.stdout)
        self.assertIn("eligible=true", self._run(entry, 49).stdout)

    def test_breaking_checklist_requires_24h(self) -> None:
        entry = self._merge({"release/checklist.json": '{"breaking_changes": true}\n'})
        thirteen = self._run(entry, 13)
        self.assertIn("eligible=false", thirteen.stdout)
        self.assertIn("risk=high", thirteen.stdout)
        self.assertIn("eligible=true", self._run(entry, 25).stdout)


if __name__ == "__main__":
    unittest.main()

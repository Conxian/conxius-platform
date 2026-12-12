"""Version manifest bump tests."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/bump_version.py"
spec = importlib.util.spec_from_file_location("bump_version_under_test", SCRIPT)
assert spec and spec.loader
bump_version_mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bump_version_mod
spec.loader.exec_module(bump_version_mod)


class BumpVersionTests(unittest.TestCase):
    def test_bumps_package_and_pyproject(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"name": "x", "version": "0.2.5"}), encoding="utf-8")
            (root / "pyproject.toml").write_text(
                '[project]\nname = "x"\nversion = "0.2.5"\n',
                encoding="utf-8",
            )
            changed = bump_version_mod.bump_version(root, "0.3.0")
            self.assertEqual(len(changed), 2)
            self.assertEqual(json.loads((root / "package.json").read_text())["version"], "0.3.0")
            self.assertIn('version = "0.3.0"', (root / "pyproject.toml").read_text())

    def test_bumps_service_manifests_and_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"version": "0.2.5"}), encoding="utf-8")
            service = root / "services" / "admin-dashboard"
            service.mkdir(parents=True)
            (service / "package.json").write_text(json.dumps({"version": "0.2.5"}), encoding="utf-8")
            (root / "README.md").write_text("Synchronized platform baseline: `v0.2.5`.\n", encoding="utf-8")
            changed = bump_version_mod.bump_version(root, "0.3.0")
            self.assertEqual(json.loads((service / "package.json").read_text())["version"], "0.3.0")
            self.assertIn("`v0.3.0`", (root / "README.md").read_text())
            self.assertIn(str(service / "package.json"), changed)
            self.assertIn(str(root / "README.md"), changed)

    def test_package_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"version": "0.2.5"}), encoding="utf-8")
            changed = bump_version_mod.bump_version(root, "1.0.0")
            self.assertEqual(changed, [str(root / "package.json")])

    def test_missing_pyproject_version_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
            with self.assertRaises(SystemExit):
                bump_version_mod.bump_version(root, "0.3.0")

    def test_no_manifests_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                bump_version_mod.bump_version(Path(tmp), "0.3.0")


if __name__ == "__main__":
    unittest.main()

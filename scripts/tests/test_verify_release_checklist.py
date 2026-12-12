"""Release checklist validator tests."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/verify_release_checklist.py"
spec = importlib.util.spec_from_file_location("verify_release_checklist_under_test", SCRIPT)
assert spec and spec.loader
checklist_mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = checklist_mod
spec.loader.exec_module(checklist_mod)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _write(repo: Path, relative: str, content: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _checklist(version: str = "0.3.0", **overrides: object) -> dict:
    base = checklist_mod.init_template(version)
    base.update(
        {
            "release_owner": "@owner",
            "release_pr": 123,
            "release_type": "minor",
            "docs": {
                "changelog_updated": True,
                "release_notes_updated": True,
                "docs_updated": False,
                "docs_updated_reason": "no doc surface changed",
                "runbooks_updated": True,
            },
            "quality": {
                "tests_passed": True,
                "client_journey_matrix": "pass",
                "test_infra_audit": "pass",
            },
            "security": {
                "secret_scan": "pass",
                "dependency_review": "pass",
                "codeql": "pass",
                "sbom": "sbom-v0.3.0.cdx.json",
                "provenance": "actions/attest-build-provenance",
            },
            "signing": {
                "attestation_trust_root": "attestations/trust/keys.json",
                "attestation_files": ["attestations/example.json"],
                "sigstore_bundles": [],
                "sigstore_waiver": "generated at release",
                "commit_signature_audit": "pass",
            },
            "promotion": {
                "source_sha": "a" * 40,
                "target_sha": "b" * 40,
                "residue_scan": "PASS",
                "required_checks": "green",
                "dwell_hours": 12,
            },
            "operations": {
                "rollback_plan": "docs/runbooks/ROLLBACK.md",
                "post_release_verification": "release.yml#post-release-verification",
            },
        }
    )
    base.update(overrides)
    return base


class ReleaseChecklistTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        _git(self.repo, "init", "-q")
        _git(self.repo, "config", "user.email", "test@example.com")
        _git(self.repo, "config", "user.name", "Test")
        _write(self.repo, "package.json", json.dumps({"version": "0.2.5"}))
        _write(self.repo, "pyproject.toml", '[project]\nname = "test"\nversion = "0.2.5"\n')
        _write(
            self.repo,
            "CHANGELOG.md",
            "# Changelog\n\n## [Unreleased]\n\n## [0.2.5] - 2026-10-19\n\n- old\n",
        )
        _write(self.repo, "attestations/trust/keys.json", "{}")
        _write(self.repo, "attestations/example.json", "{}")
        _write(self.repo, "docs/runbooks/ROLLBACK.md", "# Rollback\n")
        _write(self.repo, "release/checklist.json", json.dumps(_checklist()))
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-m", "chore: base")
        _git(self.repo, "tag", "v0.2.5")

        _write(
            self.repo,
            "CHANGELOG.md",
            "# Changelog\n\n## [Unreleased]\n\n## [0.3.0] - 2026-12-12\n\n### Added\n- feature\n\n"
            "## [0.2.5] - 2026-10-19\n\n- old\n",
        )
        _write(self.repo, "package.json", json.dumps({"version": "0.3.0"}))
        _write(self.repo, "pyproject.toml", '[project]\nname = "test"\nversion = "0.3.0"\n')
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-m", "feat: add feature")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _validate(self, checklist: dict) -> list[str]:
        return checklist_mod.validate(self.repo, checklist, "0.3.0")

    def test_valid_checklist(self) -> None:
        self.assertEqual(self._validate(_checklist()), [])

    def test_missing_changelog_section(self) -> None:
        _write(self.repo, "CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n")
        self.assertTrue(any("CHANGELOG.md" in error for error in self._validate(_checklist())))

    def test_version_mismatch(self) -> None:
        _write(self.repo, "package.json", json.dumps({"version": "0.4.0"}))
        self.assertTrue(any("package.json" in error for error in self._validate(_checklist())))

    def test_missing_tests(self) -> None:
        checklist = _checklist()
        checklist["quality"]["tests_passed"] = False
        self.assertTrue(any("tests_passed" in error for error in self._validate(checklist)))

    def test_na_without_reason(self) -> None:
        checklist = _checklist()
        checklist["quality"]["client_journey_matrix"] = "n/a"
        checklist["quality"].pop("client_journey_matrix_reason", None)
        self.assertTrue(any("client_journey_matrix" in error for error in self._validate(checklist)))

    def test_missing_rollback(self) -> None:
        checklist = _checklist()
        checklist["operations"]["rollback_plan"] = "docs/runbooks/MISSING.md"
        self.assertTrue(any("rollback_plan" in error for error in self._validate(checklist)))

    def test_breaking_requires_flag_and_migration(self) -> None:
        _git(self.repo, "commit", "--allow-empty", "-m", "feat!: break")
        checklist = _checklist()
        checklist["breaking_changes"] = False
        self.assertTrue(any("breaking changes" in error.lower() for error in self._validate(checklist)))
        checklist["breaking_changes"] = True
        checklist["release_type"] = "major"
        checklist["migration_guide"] = None
        self.assertTrue(any("migration_guide" in error for error in self._validate(checklist)))

    def test_breaking_migration_file_exists(self) -> None:
        _git(self.repo, "commit", "--allow-empty", "-m", "feat!: break")
        _write(self.repo, "docs/MIGRATION.md", "# Migration\n")
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-m", "docs: migration")
        checklist = _checklist()
        checklist["breaking_changes"] = True
        checklist["release_type"] = "minor"
        checklist["migration_guide"] = "docs/MIGRATION.md"
        self.assertEqual(self._validate(checklist), [])


if __name__ == "__main__":
    unittest.main()

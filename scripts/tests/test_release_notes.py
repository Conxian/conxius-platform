"""Release notes generation tests."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/release_notes.py"
spec = importlib.util.spec_from_file_location("release_notes_under_test", SCRIPT)
assert spec and spec.loader
release_notes = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = release_notes
spec.loader.exec_module(release_notes)


class ParseCommitTests(unittest.TestCase):
    def test_feat_scope_pr(self) -> None:
        commit = release_notes.parse_commit("a" * 40, "feat(api): add endpoint (#123)")
        self.assertEqual(commit.type, "feat")
        self.assertEqual(commit.scope, "api")
        self.assertEqual(commit.subject, "add endpoint")
        self.assertEqual(commit.pr, 123)
        self.assertFalse(commit.breaking)

    def test_breaking_bang(self) -> None:
        commit = release_notes.parse_commit("b" * 40, "feat(api)!: remove legacy endpoint")
        self.assertTrue(commit.breaking)

    def test_breaking_footer(self) -> None:
        commit = release_notes.parse_commit("c" * 40, "fix: adjust", "BREAKING CHANGE: clients must migrate")
        self.assertTrue(commit.breaking)
        self.assertEqual(commit.breaking_text, "clients must migrate")

    def test_non_conventional(self) -> None:
        commit = release_notes.parse_commit("d" * 40, "Merge branch")
        self.assertEqual(commit.type, "other")


class SemverBumpTests(unittest.TestCase):
    def test_breaking_major(self) -> None:
        commits = [release_notes.parse_commit("a" * 40, "feat!: break")]
        self.assertEqual(release_notes.semver_bump(commits), "major")

    def test_feat_minor(self) -> None:
        commits = [release_notes.parse_commit("a" * 40, "feat: add")]
        self.assertEqual(release_notes.semver_bump(commits), "minor")

    def test_fix_patch(self) -> None:
        commits = [release_notes.parse_commit("a" * 40, "fix: bug")]
        self.assertEqual(release_notes.semver_bump(commits), "patch")

    def test_empty_none(self) -> None:
        self.assertEqual(release_notes.semver_bump([]), "none")


class RenderTests(unittest.TestCase):
    def test_changelog_sections_and_link(self) -> None:
        commits = [
            release_notes.parse_commit("a" * 40, "feat(api): add (#1)"),
            release_notes.parse_commit("b" * 40, "fix: bug (#2)"),
            release_notes.parse_commit("c" * 40, "feat!: break (#3)", "BREAKING CHANGE: migrate"),
        ]
        text = release_notes.render_changelog(commits, "0.3.0", "2026-12-12", "Conxian/conxius-platform")
        self.assertIn("## [0.3.0] - 2026-12-12", text)
        self.assertIn("### Breaking Changes", text)
        self.assertIn("### Added", text)
        self.assertIn("### Fixed", text)
        self.assertIn("https://github.com/Conxian/conxius-platform/pull/1", text)
        self.assertIn("> migrate", text)

    def test_notes_compare_link(self) -> None:
        commits = [release_notes.parse_commit("a" * 40, "feat: add (#1)")]
        text = release_notes.render_notes(commits, "0.3.0", "v0.2.5", "Conxian/conxius-platform")
        self.assertIn("## v0.3.0", text)
        self.assertIn("### Highlights", text)
        self.assertIn("compare/v0.2.5...v0.3.0", text)


class ChangelogWriteTests(unittest.TestCase):
    def test_write_changelog_preserves_unreleased_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "CHANGELOG.md"
            path.write_text(
                "# Changelog\n\n## [Unreleased]\n\n- manual note\n\n## [0.2.5] - 2026-10-19\n\n- old\n",
                encoding="utf-8",
            )
            release_notes.write_changelog(
                path,
                "## [0.3.0] - 2026-12-12\n\n### Added\n- feature\n",
                "0.3.0",
            )
            text = path.read_text(encoding="utf-8")
            self.assertIn("## [0.3.0] - 2026-12-12", text)
            self.assertIn("### Notes", text)
            self.assertIn("manual note", text)
            self.assertIn("## [Unreleased]", text)


if __name__ == "__main__":
    unittest.main()

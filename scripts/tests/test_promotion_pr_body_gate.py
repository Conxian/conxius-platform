"""Bind the generated promotion PR body to the promotion policy gate.

PR #1880 merged with a red `Enforce branch promotion rules` check because the
gate started requiring a `Required approvers (CODEOWNERS)` line while the
Auto-Promotion body template still omitted it. A generated pack must satisfy the
gate by construction, so this test renders the real template and feeds it to the
real policy.

A second test proves the binding is not vacuous: removing the approver line must
still be rejected, otherwise this file would pass against a weakened gate.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
POLICY_SCRIPT = ROOT / "scripts" / "branch_promotion_policy.py"
BODY_SCRIPT = ROOT / "scripts" / "promotion_pr_body.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


policy = _load("promotion_policy_for_body_gate_test", POLICY_SCRIPT)
body_builder = _load("promotion_pr_body_under_test", BODY_SCRIPT)

REPO = "Conxian/conxius-platform"
SOURCE = "a" * 40
TARGET = "b" * 40
WINDOW = f"{TARGET}..{SOURCE}"


def _body(source: str = "staged", target: str = "main", *, approvers: str | None = None) -> str:
    return body_builder.build_body(
        source=source,
        target=target,
        source_sha=SOURCE,
        target_sha=TARGET,
        window=WINDOW,
        commit_summary="abc1234 test commit",
        residue_token="Residue scan result: PASS",
        residue_summary="Residue scan: 1 production file(s)\n  summary: 0 blocking",
        changed_files=".github/workflows/auto-promotion.yml",
        ci_run_url="https://github.com/Conxian/conxius-platform/actions/runs/49715294545",
        approvers_line=approvers,
    )


def _event(body: str, head_ref: str, base_ref: str) -> dict:
    return {
        "repository": {"full_name": REPO},
        "pull_request": {
            "number": 1,
            "body": body,
            "base": {"ref": base_ref, "sha": TARGET, "repo": {"full_name": REPO}},
            "head": {"ref": head_ref, "sha": SOURCE, "repo": {"full_name": REPO}},
            "user": {"login": "automation"},
        },
    }


def _validate(body: str, head_ref: str, base_ref: str) -> list[str]:
    ctx = policy.context_from_event(_event(body, head_ref, base_ref))
    return policy.validate_pull_request(ctx)


class GeneratedPackSatisfiesGateTests(unittest.TestCase):
    def test_staged_to_main_pack_is_accepted(self) -> None:
        body = _body()
        errors = _validate(body, f"promotion/staged-to-main-{SOURCE}", "main")
        self.assertEqual(errors, [], f"generated staged->main pack rejected: {errors}")

    def test_staged_to_main_pack_records_approver_field(self) -> None:
        body = _body()
        self.assertRegex(
            body,
            r"(?m)^- Required approvers \(CODEOWNERS\): MISSING\b",
            "the generated pack must record the approver field as MISSING",
        )
        self.assertEqual(
            policy.missing_mandatory_fields(body), ["Required approvers (CODEOWNERS)"]
        )

    def test_dev_to_staged_pack_is_accepted(self) -> None:
        body = _body("dev", "staged")
        errors = _validate(body, f"promotion/dev-to-staged-{SOURCE}", "staged")
        self.assertEqual(errors, [], f"generated dev->staged pack rejected: {errors}")

    def test_generated_pack_contains_the_tokens_the_gate_reads(self) -> None:
        body = _body()
        for heading in (
            "#### Promotion metadata",
            "#### Mainnet-only production scope",
            "#### Contamination and residue proof",
            "#### Successful production validation",
        ):
            self.assertIn(heading, body)
        self.assertIn("Required checks: green", body)
        self.assertIn("Residue scan result: PASS", body)
        self.assertIn(f"- Promotion source SHA: `{SOURCE}`", body)

    def test_title_names_route_and_source_revision(self) -> None:
        title = body_builder.build_title("staged", "main", SOURCE)
        self.assertTrue(title.startswith("PROMOTION:STAGED->MAIN — "), title)
        self.assertTrue(title.endswith(SOURCE[:12]), title)


class GateStillRequiresApproverFieldTests(unittest.TestCase):
    def test_omitted_approver_line_is_rejected(self) -> None:
        body = "\n".join(
            line
            for line in _body().splitlines()
            if "Required approvers (CODEOWNERS)" not in line
        )
        errors = _validate(body, f"promotion/staged-to-main-{SOURCE}", "main")
        self.assertTrue(
            any("Required approvers (CODEOWNERS)" in error for error in errors),
            f"gate accepted a pack with no approver field: {errors}",
        )

    def test_cli_renders_files_the_workflow_consumes(self) -> None:
        env = {
            "SOURCE": "staged",
            "TARGET": "main",
            "SOURCE_SHA": SOURCE,
            "TARGET_SHA": TARGET,
            "COMMIT_WINDOW": WINDOW,
            "COMMIT_SUMMARY": "abc1234 test commit",
            "RESIDUE_TOKEN": "Residue scan result: PASS",
            "RESIDUE_SUMMARY": "Residue scan: 0 blocking",
            "CHANGED_FILES": ".github/workflows/auto-promotion.yml",
            "CI_RUN_URL": "https://github.com/Conxian/conxius-platform/actions/runs/1",
            "PATH": "/usr/bin:/bin",
        }
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(BODY_SCRIPT)],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            body = (Path(tmp) / "pr_body.md").read_text(encoding="utf-8")
            title = (Path(tmp) / "pr_title.txt").read_text(encoding="utf-8")
        self.assertIn("- Required approvers (CODEOWNERS): MISSING", body)
        self.assertTrue(title.startswith("PROMOTION:STAGED->MAIN — "), title)
        errors = _validate(body, f"promotion/staged-to-main-{SOURCE}", "main")
        self.assertEqual(errors, [], f"CLI-rendered pack rejected: {errors}")


class GoldenBodyTests(unittest.TestCase):
    """Pin the rendered pack against the template that shipped before #1880.

    `pr_body_staged_to_main_pre_1880.md` was captured by running the inline
    renderer that lived in `auto-promotion.yml` before it was extracted. The
    dev->staged pack must stay byte-identical to it; the staged->main pack must
    differ by exactly one added line. A cosmetic template edit now fails here
    instead of silently changing the published evidence pack.
    """

    FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "promotion"
    APPROVER_PREFIX = "- Required approvers (CODEOWNERS):"

    def _render(self, source: str, target: str) -> str:
        return body_builder.build_body(
            source=source,
            target=target,
            source_sha=SOURCE,
            target_sha=TARGET,
            window=WINDOW,
            commit_summary="abc123 feat: one\ndef456 fix: two",
            residue_token="RESIDUE_CLEAN",
            residue_summary="no residue",
            changed_files="scripts/a.py, docs/b.md",
            ci_run_url="https://example/run/1",
        )

    def _fixture(self, name: str) -> str:
        return (self.FIXTURES / name).read_text(encoding="utf-8")

    def test_dev_to_staged_matches_the_historical_template(self) -> None:
        self.assertEqual(
            self._render("dev", "staged"),
            self._fixture("pr_body_dev_to_staged.md"),
        )

    def test_staged_to_main_adds_only_the_approver_line(self) -> None:
        rendered = self._render("staged", "main")
        self.assertEqual(rendered, self._fixture("pr_body_staged_to_main.md"))

        added = [line for line in rendered.splitlines() if line.startswith(self.APPROVER_PREFIX)]
        self.assertEqual(len(added), 1, "the approver line must appear exactly once")
        self.assertIn("MISSING", added[0])

        without_approver = "".join(
            line for line in rendered.splitlines(keepends=True)
            if not line.startswith(self.APPROVER_PREFIX)
        )
        self.assertEqual(without_approver, self._fixture("pr_body_staged_to_main_pre_1880.md"))


if __name__ == "__main__":
    unittest.main()

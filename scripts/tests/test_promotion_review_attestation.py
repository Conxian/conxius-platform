"""Review-attestation tests for the staged -> main evidence pack.

The pack must state whether a code owner signed off. Omission is rejected
because it reads as "not applicable"; `MISSING` plus a reason is accepted but
reported, so a reader can tell a complete pack from a declared gap.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/branch_promotion_policy.py"
spec = importlib.util.spec_from_file_location("promotion_review_policy_under_test", SCRIPT)
assert spec and spec.loader
policy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = policy
spec.loader.exec_module(policy)

SOURCE = "d" * 40
TARGET = "e" * 40
REPO = "Conxian/policy-test"


def _pack(approvers_line: str | None) -> str:
    metadata = (
        f"- Promotion source SHA: `{SOURCE}`\n"
        f"- Promotion target-base SHA: `{TARGET}`\n"
        f"- Promotion commit window: `{TARGET}..{SOURCE}`"
    )
    if approvers_line is not None:
        metadata += "\n" + approvers_line
    return f"""### Mainnet acceptance evidence pack
#### Promotion metadata
{metadata}
#### Mainnet-only production scope
Synthetic policy fixture.
#### Contamination and residue proof
Residue scan result: PASS
#### Successful production validation
CI run: https://github.com/Conxian/policy-test/actions/runs/123456789
Required checks: green
"""


def _event(body: str) -> dict:
    return {
        "repository": {"full_name": REPO},
        "pull_request": {
            "number": 7,
            "body": body,
            "base": {"ref": "main", "sha": TARGET, "repo": {"full_name": REPO}},
            "head": {
                "ref": f"promotion/staged-to-main-{SOURCE}",
                "sha": SOURCE,
                "repo": {"full_name": REPO},
            },
            "user": {"login": "operator"},
        },
    }


def _run(body: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "event.json"
        path.write_text(json.dumps(_event(body)), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--event-path", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )


class ReviewAttestationTests(unittest.TestCase):
    def test_omitted_approver_field_is_rejected(self):
        result = _run(_pack(None))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Required approvers (CODEOWNERS)", result.stderr)
        self.assertIn("omitting the field is a spec violation", result.stderr)

    def test_missing_marker_is_accepted_and_reported(self):
        result = _run(_pack("- Required approvers (CODEOWNERS): MISSING — admin bypass used"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("NOTICE", result.stdout)
        self.assertIn("declared gap", result.stdout)

    def test_recorded_approver_is_accepted_without_notice(self):
        result = _run(_pack("- Required approvers (CODEOWNERS): @codeowner-1, @codeowner-2"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("NOTICE", result.stdout)

    def test_heading_alone_does_not_satisfy_the_field(self):
        result = _run(
            _pack("- Required approvers (CODEOWNERS) who signed off: omitted")
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Required approvers (CODEOWNERS):", result.stderr)

    def test_missing_marker_helper_ignores_complete_field(self):
        self.assertEqual(policy.missing_mandatory_fields(_pack(None)), [])
        self.assertEqual(
            policy.missing_mandatory_fields(
                _pack("- Required approvers (CODEOWNERS): @someone")
            ),
            [],
        )
        self.assertEqual(
            policy.missing_mandatory_fields(
                _pack("- Required approvers (CODEOWNERS): MISSING — none")
            ),
            ["Required approvers (CODEOWNERS)"],
        )


if __name__ == "__main__":
    unittest.main()

"""Tests for the branch-protection contract verifier.

The contract exists because of PR #1880: a ruleset carrying both required status
checks and an OrganizationAdmin bypass let `gh pr merge --admin` land a red
commit on main. These tests pin the invariant that detects it.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import urllib.error
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify_branch_protection.py"

spec = importlib.util.spec_from_file_location("verify_branch_protection_under_test", SCRIPT)
assert spec and spec.loader
verifier = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = verifier
spec.loader.exec_module(verifier)

MAIN = "refs/heads/main"
CHECKS = ["Enforce branch promotion rules", "All required checks complete"]

MANIFEST = {"mandatoryStatusChecks": CHECKS}


def ruleset(
    name: str,
    *,
    contexts: list[str] | None = None,
    bypass: list[dict] | None = None,
    review: bool = False,
    targets: list[str] | None = None,
    enforcement: str = "active",
) -> dict:
    rules: list[dict] = []
    if contexts:
        rules.append(
            {
                "type": "required_status_checks",
                "parameters": {
                    "required_status_checks": [{"context": c} for c in contexts]
                },
            }
        )
    if review:
        rules.append({"type": "pull_request", "parameters": {"required_approving_review_count": 1}})
    return {
        "name": name,
        "enforcement": enforcement,
        "targets": targets or [MAIN],
        "conditions": {"ref_name": {"include": targets or [MAIN], "exclude": []}},
        "rules": rules,
        "bypass_actors": bypass or [],
    }


class InvariantTests(unittest.TestCase):
    def test_split_rulesets_satisfy_the_contract(self) -> None:
        live = [
            ruleset("main-required-checks", contexts=CHECKS),
            ruleset("main", review=True, bypass=[{"actor_type": "OrganizationAdmin", "bypass_mode": "pull_request"}]),
        ]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertEqual(violations, [])

    def test_the_1880_shape_is_a_violation(self) -> None:
        live = [
            ruleset(
                "main",
                contexts=CHECKS,
                review=True,
                bypass=[{"actor_type": "OrganizationAdmin", "bypass_mode": "pull_request"}],
            )
        ]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertTrue(
            any("bypass actor" in violation for violation in violations), violations
        )

    def test_a_bypassed_ruleset_cannot_satisfy_a_mandatory_context(self) -> None:
        live = [
            ruleset("main-required-checks", contexts=CHECKS[:1]),
            ruleset(
                "main",
                contexts=CHECKS[1:],
                bypass=[{"actor_type": "OrganizationAdmin", "bypass_mode": "always"}],
            ),
        ]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertTrue(
            any("not enforced by any bypass-free ruleset" in v for v in violations),
            violations,
        )

    def test_missing_mandatory_context_is_a_violation(self) -> None:
        live = [ruleset("main-required-checks", contexts=CHECKS[:1]), ruleset("main", review=True)]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertTrue(any("All required checks complete" in v for v in violations), violations)

    def test_disabled_ruleset_does_not_count(self) -> None:
        live = [
            ruleset("main-required-checks", contexts=CHECKS, enforcement="disabled"),
            ruleset("main", review=True),
        ]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertTrue(violations)

    def test_no_ruleset_covering_main_is_a_violation(self) -> None:
        live = [ruleset("main-required-checks", contexts=CHECKS, targets=["refs/heads/release/**"])]
        violations, _ = verifier.evaluate(live, MANIFEST)
        self.assertTrue(any("No active ruleset covers" in v for v in violations), violations)

    def test_review_rule_is_reported(self) -> None:
        live = [ruleset("main-required-checks", contexts=CHECKS), ruleset("main", review=True)]
        _, notes = verifier.evaluate(live, MANIFEST)
        self.assertTrue(any("review rule present" in note for note in notes), notes)


class ErrorMessageTests(unittest.TestCase):
    """A ruleset read that fails must say why, and must never read as compliant."""

    def _error(self, code: int, reason: str = "Forbidden") -> urllib.error.HTTPError:
        return urllib.error.HTTPError(
            "https://api.github.com/repos/Conxian/conxius-platform/rulesets",
            code,
            reason,
            {},
            None,
        )

    def test_403_names_the_missing_permission(self) -> None:
        message = verifier.explain_http_error(self._error(403), "Conxian/conxius-platform")
        self.assertIn("Administration read", message)
        self.assertIn("unverified, not compliant", message)

    def test_401_says_the_token_is_rejected(self) -> None:
        message = verifier.explain_http_error(self._error(401, "Unauthorized"),
                                              "Conxian/conxius-platform")
        self.assertIn("rejected", message)
        self.assertIn("unverified, not compliant", message)

    def test_unknown_status_is_reported_verbatim(self) -> None:
        message = verifier.explain_http_error(self._error(502, "Bad Gateway"),
                                              "Conxian/conxius-platform")
        self.assertIn("HTTP 502", message)


if __name__ == "__main__":
    unittest.main()

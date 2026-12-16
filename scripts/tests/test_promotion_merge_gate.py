"""Regression tests for the promotion merge gate.

PR #1880 merged while `Enforce branch promotion rules` was red because the
automation merged without reading the check-run rollup. These tests pin the
decision function that replaced that blind retry loop.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "promotion_merge_gate.py"

spec = importlib.util.spec_from_file_location("promotion_merge_gate_under_test", SCRIPT)
assert spec and spec.loader
gate = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = gate
spec.loader.exec_module(gate)


def run(
    name: str,
    conclusion: str | None,
    status: str = "completed",
    run_id: int = 1,
    workflow_run_id: str | None = None,
) -> dict:
    details_url = (
        f"https://github.com/Conxian/conxius-platform/actions/runs/{workflow_run_id}/job/1"
        if workflow_run_id
        else None
    )
    return {
        "name": name,
        "conclusion": conclusion,
        "status": status,
        "id": run_id,
        "details_url": details_url,
    }


class ClassifyTests(unittest.TestCase):
    def test_all_green_is_ready(self) -> None:
        state, reasons = gate.classify(
            [run("ci / validate", "success"), run("Enforce branch promotion rules", "success")]
        )
        self.assertEqual((state, reasons), (gate.READY, []))

    def test_a_red_check_blocks_the_merge(self) -> None:
        state, reasons = gate.classify(
            [
                run("ci / validate", "success"),
                run("Enforce branch promotion rules", "failure"),
            ]
        )
        self.assertEqual(state, gate.FAILED)
        self.assertEqual(reasons, ["Enforce branch promotion rules:failure"])

    def test_a_running_check_blocks_the_merge(self) -> None:
        state, reasons = gate.classify(
            [
                run("ci / validate", "success"),
                run("All required checks complete", None, status="in_progress"),
            ]
        )
        self.assertEqual(state, gate.PENDING)
        self.assertEqual(reasons, ["running: All required checks complete"])

    def test_missing_mandatory_context_is_not_ready(self) -> None:
        state, reasons = gate.classify(
            [run("ci / validate", "success")],
            ["Enforce branch promotion rules", "All required checks complete"],
        )
        self.assertEqual(state, gate.PENDING)
        self.assertEqual(
            reasons,
            ["not reported: Enforce branch promotion rules, All required checks complete"],
        )

    def test_cancelled_is_a_failure_not_a_pass(self) -> None:
        state, _ = gate.classify([run("ci / validate", "cancelled")])
        self.assertEqual(state, gate.FAILED)

    def test_superseded_run_does_not_fail_the_gate(self) -> None:
        state, reasons = gate.classify(
            [
                run("Enforce branch promotion rules", "failure", run_id=10),
                run("Enforce branch promotion rules", "success", run_id=11),
            ]
        )
        self.assertEqual((state, reasons), (gate.READY, []))

    def test_newest_run_is_the_one_judged(self) -> None:
        state, _ = gate.classify(
            [
                run("Enforce branch promotion rules", "success", run_id=10),
                run("Enforce branch promotion rules", "failure", run_id=11),
            ]
        )
        self.assertEqual(state, gate.FAILED)

    def test_empty_rollup_is_pending_when_contexts_are_mandatory(self) -> None:
        state, _ = gate.classify([], ["All required checks complete"])
        self.assertEqual(state, gate.PENDING)


if __name__ == "__main__":
    unittest.main()


class OwnRunTests(unittest.TestCase):
    """The driver must not wait on its own check run.

    Measured on promotion PRs #1886, #1891 and #1893: the log read
    `running: Create immutable promotion candidate` until the 25-minute limit,
    because the gate judged the very job that was waiting.
    """

    def test_own_running_check_is_ignored(self) -> None:
        state, reasons = gate.classify(
            [
                run("Conformance", "success"),
                run("Create immutable promotion candidate", None, "in_progress",
                    workflow_run_id="49754218043"),
            ],
            ["Conformance"],
            own_run_id="49754218043",
        )
        self.assertEqual(state, gate.READY, reasons)

    def test_another_runs_pending_check_still_blocks(self) -> None:
        state, reasons = gate.classify(
            [
                run("Conformance", "success"),
                run("Slow job", None, "in_progress", workflow_run_id="111"),
            ],
            ["Conformance"],
            own_run_id="49754218043",
        )
        self.assertEqual(state, gate.PENDING)
        self.assertIn("Slow job", " ".join(reasons))

    def test_no_own_run_id_keeps_the_old_behaviour(self) -> None:
        state, _ = gate.classify(
            [run("Create immutable promotion candidate", None, "in_progress",
                 workflow_run_id="49754218043")],
            [],
            own_run_id=None,
        )
        self.assertEqual(state, gate.PENDING)

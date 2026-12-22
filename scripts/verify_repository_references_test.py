#!/usr/bin/env python3
"""Tests for the live repository-references reconciliation.

The offline half of the verifier only checks recorded states against each other, so a
deleted or newly created repository passes every gate. These tests pin the live behaviour
that actually catches that drift, using injected transports rather than the network.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_repository_references as verifier  # noqa: E402


def _refs(**states: str) -> dict:
    return {name.replace("__", "/"): {"state": state} for name, state in states.items()}


class OrgMembershipTests(unittest.TestCase):
    def _run(self, recorded: dict, live: set[str]) -> list[str]:
        errors: list[str] = []
        with mock.patch.object(verifier, "_fetch_org_repositories", return_value=live):
            verifier._reconcile_org_membership(recorded, errors, token="fake")
        return errors

    def test_matching_sets_produce_no_errors(self):
        errors = self._run(
            _refs(Conxian__a="active", Conxian__b="active"),
            {"Conxian/a", "Conxian/b"},
        )
        self.assertEqual(errors, [])

    def test_repository_created_after_snapshot_is_detected(self):
        # This is the governance-provider / dual-spiral failure mode: the repo exists but
        # was never recorded, so every per-repository check skips it.
        errors = self._run(_refs(Conxian__a="active"), {"Conxian/a", "Conxian/new"})
        self.assertEqual(len(errors), 1)
        self.assertIn("Conxian/new", errors[0])
        self.assertIn("absent from repository-references.json", errors[0])

    def test_recorded_live_repository_missing_from_org_is_detected(self):
        errors = self._run(_refs(Conxian__a="active", Conxian__gone="active"), {"Conxian/a"})
        self.assertEqual(len(errors), 1)
        self.assertIn("Conxian/gone", errors[0])
        self.assertIn("does not list it", errors[0])

    def test_deleted_tombstone_is_not_expected_live(self):
        errors = self._run(
            _refs(Conxian__a="active", Conxian__dead="deleted"),
            {"Conxian/a"},
        )
        self.assertEqual(errors, [])

    def test_transport_failure_is_reported_not_swallowed(self):
        errors: list[str] = []
        with mock.patch.object(
            verifier, "_fetch_org_repositories", side_effect=OSError("boom")
        ):
            verifier._reconcile_org_membership(_refs(Conxian__a="active"), errors, token="fake")
        self.assertEqual(len(errors), 1)
        self.assertIn("organization listing failed", errors[0])


class PerRepositoryTests(unittest.TestCase):
    def _run(self, recorded: dict, observed: dict[str, tuple[str, dict]]) -> list[str]:
        """Isolate the per-repository checks by making org membership agree with `recorded`."""
        errors: list[str] = []
        membership = {n for n, i in recorded.items() if i.get("state") != "deleted"}
        with mock.patch.object(verifier, "_fetch", side_effect=lambda n, t: observed[n]):
            with mock.patch.object(verifier, "_fetch_org_repositories", return_value=membership):
                verifier._reconcile_live(recorded, errors)
        return errors

    def test_deleted_but_recorded_active_fails(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "fake"}):
            with mock.patch.object(verifier, "_fetch_org_repositories", return_value=set()):
                errors = self._run(
                    _refs(Conxian__a="active"), {"Conxian/a": ("deleted", {})}
                )
        self.assertEqual(len(errors), 1)
        self.assertIn("does not exist on GitHub", errors[0])

    def test_deleted_and_recorded_deleted_passes(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "fake"}):
            with mock.patch.object(verifier, "_fetch_org_repositories", return_value=set()):
                errors = self._run(
                    _refs(Conxian__a="deleted"), {"Conxian/a": ("deleted", {})}
                )
        self.assertEqual(errors, [])

    def test_reactivated_archive_is_detected(self):
        # conxian.github.io: recorded archived, GitHub says active.
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "fake"}):
            with mock.patch.object(verifier, "_fetch_org_repositories", return_value=set()):
                errors = self._run(
                    _refs(Conxian__a="archived"),
                    {"Conxian/a": ("active", {"pushed_at": "2026-12-13", "has_pages": True})},
                )
        self.assertEqual(len(errors), 1)
        self.assertIn("recorded as 'archived'", errors[0])

    def test_fails_closed_without_token(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            errors = self._run(_refs(Conxian__a="active"), {"Conxian/a": ("active", {})})
        self.assertEqual(len(errors), 1)
        self.assertIn("no GITHUB_TOKEN", errors[0])


if __name__ == "__main__":
    unittest.main()

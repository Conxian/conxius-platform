#!/usr/bin/env python3
"""Self-tests for the adapter boundary guard."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from verify_adapter_boundaries import violations


class AdapterBoundaryGuardTests(unittest.TestCase):
    def _check(self, source: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "adapter.py").write_text(source, encoding="utf-8")
            return violations(Path(tmp))

    def test_rejects_defaults_table(self) -> None:
        self.assertTrue(self._check("_BRIDGE_DEFAULTS = {'getOperatorCount': 15}\n"))

    def test_rejects_sha256_selector(self) -> None:
        self.assertTrue(self._check("import hashlib\nhashlib.sha256(b'getOperatorCount()')\n"))

    def test_rejects_constant_stub_returns(self) -> None:
        self.assertTrue(self._check("async def get_block(self):\n    return 0\n"))
        self.assertTrue(self._check("async def get_transactions(self):\n    return []\n"))

    def test_rejects_declared_metrics_marked_active(self) -> None:
        self.assertTrue(self._check("StakingMetrics(is_active=True)\n"))

    def test_accepts_fail_closed_adapter(self) -> None:
        source = (
            "async def get_block(self):\n"
            "    raise NotImplementedError('no block RPC')\n"
            "async def is_healthy(self):\n"
            "    return False\n"
        )
        self.assertEqual(self._check(source), [])


if __name__ == "__main__":
    unittest.main()

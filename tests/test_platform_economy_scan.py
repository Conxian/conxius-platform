from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_platform_economy.py"

_spec = importlib.util.spec_from_file_location("verify_platform_economy", SCRIPT)
assert _spec and _spec.loader
economy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(economy)

WALLET_CONTRACT = {
    "schemaVersion": 1,
    "ownerRepository": "Conxian/conxius-wallet",
    "consumer": "client",
    "boundary": "sdk-only",
    "platformMay": [],
    "platformMustNot": [],
    "requiredEvidence": [],
    "resourcePolicy": {"destructiveMigration": False},
    "availability": "unavailable",
}


def write(root: Path, relative: str, payload) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return path


def sandbox() -> tempfile.TemporaryDirectory:
    tmp = tempfile.TemporaryDirectory()
    write(Path(tmp.name), "platform/wallet-capability-sdk.contract.json", WALLET_CONTRACT)
    return tmp


class RealRepositoryTest(unittest.TestCase):
    def test_repository_satisfies_its_own_boundary(self):
        self.assertEqual(economy.scan(ROOT), [])


class ProviderManifestTest(unittest.TestCase):
    def manifest(self, custody: bool) -> dict:
        return {
            "provider": {"id": "platform"},
            "capabilities": [{"capabilityId": "platform.monitor-control", "custody": custody}],
        }

    def test_false_custody_is_a_prohibition_not_a_violation(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/provider-manifests/a.manifest.json", self.manifest(False))
            self.assertEqual(economy.scan(Path(tmp)), [])

    def test_true_custody_fails_by_name(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/provider-manifests/a.manifest.json", self.manifest(True))
            violations = economy.scan(Path(tmp))
            self.assertTrue(
                any("platform.monitor-control.custody must be false" in v for v in violations),
                violations,
            )

    def test_missing_custody_fails_because_absence_is_not_a_prohibition(self):
        with sandbox() as tmp:
            payload = self.manifest(False)
            del payload["capabilities"][0]["custody"]
            write(Path(tmp), "platform/provider-manifests/a.manifest.json", payload)
            violations = economy.scan(Path(tmp))
            self.assertTrue(any("custody must be false" in v for v in violations), violations)


class OfferBoundaryTest(unittest.TestCase):
    def catalog(self, delivery_mode: str, availability: str | None = None) -> dict:
        offer = {
            "id": "governance-execution",
            "deliveryMode": delivery_mode,
            "requiresCapabilities": ["proposal-execute", "treasury-observe"],
        }
        if availability is not None:
            offer["availability"] = availability
        return {"offers": [offer]}

    def test_client_owned_execution_offer_is_allowed(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/offers.catalog.json", self.catalog("client-owned"))
            write(Path(tmp), "platform/derived-offers.json", self.catalog("client-owned", "unavailable"))
            self.assertEqual(economy.scan(Path(tmp)), [])

    def test_platform_owned_execution_offer_fails(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/offers.catalog.json", self.catalog("managed"))
            violations = economy.scan(Path(tmp))
            self.assertTrue(any("must stay client-owned" in v for v in violations), violations)

    def test_available_execution_offer_fails(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/derived-offers.json", self.catalog("client-owned", "available"))
            violations = economy.scan(Path(tmp))
            self.assertTrue(any("must stay unavailable" in v for v in violations), violations)


class SubstringScanTest(unittest.TestCase):
    def test_economics_token_in_a_platform_contract_fails(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/some.contract.json", {"note": "the platform takes a protocol_fee"})
            violations = economy.scan(Path(tmp))
            self.assertTrue(any("protocol_fee" in v for v in violations), violations)

    def test_legacy_and_ignored_paths_are_not_scanned(self):
        with sandbox() as tmp:
            write(Path(tmp), "platform/tests/fixture.json", {"note": "treasury"})
            write(Path(tmp), "platform/docs/note.json", {"note": "treasury"})
            self.assertEqual(economy.scan(Path(tmp)), [])

    def test_wallet_contract_must_stay_sdk_only_and_non_destructive(self):
        with sandbox() as tmp:
            write(
                Path(tmp),
                "platform/wallet-capability-sdk.contract.json",
                {**WALLET_CONTRACT, "boundary": "platform-managed"},
            )
            violations = economy.scan(Path(tmp))
            self.assertTrue(any("SDK-only" in v for v in violations), violations)


if __name__ == "__main__":
    unittest.main()

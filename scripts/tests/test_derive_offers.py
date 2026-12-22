from __future__ import annotations

import contextlib
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
DERIVE = ROOT / "scripts" / "derive_offers.py"
VERIFY = ROOT / "scripts" / "verify_offers_catalog.py"
ARTIFACT_GATE = ROOT / "scripts" / "verify_derived_offers_artifact.py"
CATALOG = ROOT / "platform" / "offers.catalog.json"
REGISTRY = ROOT / "schemas" / "capabilities.json"

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


derive_module = _load("derive_offers", DERIVE)

@contextlib.contextmanager
def _temp_artifact(payload: dict):
    original = artifact_module.ARTIFACT
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "derived-offers.json"
        path.write_text(json.dumps(payload))
        artifact_module.ARTIFACT = path
        try:
            yield path
        finally:
            artifact_module.ARTIFACT = original


def _tempdir():
    return tempfile.TemporaryDirectory()

verify_module = _load("verify_offers_catalog", VERIFY)
artifact_module = _load("verify_derived_offers_artifact", ARTIFACT_GATE)


def supported(capability_id: str = "cap-a", **overrides) -> dict:
    disposition = {
        "lifecycleState": "production-supported",
        "ownerRepository": "Conxian/conxius-platform",
        "productionSupported": True,
        "evidence": "provider-manifest",
        "evidenceRefs": ["https://example.org/evidence/1"],
        "bitcoinRooted": True,
        "note": "fixture",
        "evidenceObservedAt": "2026-11-30T11:00:00Z",
        "maxEvidenceAgeSeconds": 86400,
    }
    disposition.update(overrides)
    return {"id": capability_id, "sideEffectClass": "read", "disposition": disposition}


def catalog(*requires: str) -> dict:
    return {
        "contractVersion": "1.0.0",
        "minimumEvidenceClass": "provider-manifest",
        "offers": [
            {
                "id": "offer-a",
                "name": "Offer A",
                "description": "fixture",
                "deliveryMode": "managed",
                "customerFacing": True,
                "tier": "supported",
                "requiresCapabilities": list(requires) or ["cap-a"],
            }
        ],
    }


def registry(*capabilities: dict) -> dict:
    return {"capabilities": list(capabilities) or [supported()]}


def reasons(result: dict) -> list[str]:
    return [item["reason"] for item in result["offers"][0]["blocking"]]


class DerivationTests(unittest.TestCase):
    def derive(self, cat: dict, reg: dict) -> dict:
        return derive_module.derive(cat, reg, NOW)

    def test_an_evidenced_fresh_capability_makes_the_offer_available(self):
        result = self.derive(catalog(), registry())
        self.assertEqual(result["offers"][0]["availability"], "available")
        self.assertEqual(result["summary"]["available"], 1)
        self.assertEqual(result["offers"][0]["blocking"], [])

    def test_an_unsupported_capability_blocks_with_a_named_reason(self):
        result = self.derive(catalog(), registry(supported(productionSupported=False, lifecycleState="known")))
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertIn("not-production-supported", reasons(result))
        self.assertEqual(result["offers"][0]["supportedCapabilities"], 0)

    def test_a_state_that_contradicts_support_is_rejected(self):
        result = self.derive(catalog(), registry(supported(lifecycleState="healthy")))
        self.assertIn("state-contradicts-support", reasons(result))

    def test_evidence_without_a_reference_blocks(self):
        result = self.derive(catalog(), registry(supported(evidenceRefs=[])))
        self.assertIn("no-evidence-reference", reasons(result))

    def test_a_declaration_only_capability_cannot_back_an_offer(self):
        result = self.derive(catalog(), registry(supported(evidence="declaration-only")))
        self.assertIn("evidence-class-insufficient", reasons(result))

    def test_independent_review_satisfies_the_minimum(self):
        result = self.derive(catalog(), registry(supported(evidence="independent-review")))
        self.assertEqual(result["offers"][0]["availability"], "available")

    def test_a_missing_observation_timestamp_blocks_rather_than_passing(self):
        capability = supported()
        del capability["disposition"]["evidenceObservedAt"]
        result = self.derive(catalog(), registry(capability))
        self.assertIn("no-observation-timestamp", reasons(result))

    def test_stale_evidence_blocks(self):
        observed = (NOW - timedelta(days=3)).isoformat().replace("+00:00", "Z")
        result = self.derive(catalog(), registry(supported(evidenceObservedAt=observed)))
        self.assertIn("evidence-stale", reasons(result))

    def test_an_unparseable_timestamp_blocks(self):
        result = self.derive(catalog(), registry(supported(evidenceObservedAt="not-a-date")))
        self.assertIn("unparseable-observation-timestamp", reasons(result))

    def test_an_unknown_capability_blocks(self):
        result = self.derive(catalog("cap-does-not-exist"), registry())
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertIn("capability-missing", reasons(result))

    def test_one_good_capability_cannot_carry_a_bad_one(self):
        result = self.derive(
            catalog("cap-a", "cap-b"),
            registry(supported(), supported("cap-b", productionSupported=False, lifecycleState="known")),
        )
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertEqual(result["offers"][0]["supportedCapabilities"], 1)


class CatalogGateTests(unittest.TestCase):
    def run_gate(self, cat: dict, reg: dict | None = None) -> None:
        verify_module.CATALOG = self.write(cat)
        verify_module.REGISTRY = self.write(reg or registry())
        verify_module.REFERENCES = self.write({"repositories": {"Conxian/conxius-platform": {"state": "active"}}})
        verify_module.main()

    def write(self, payload: dict) -> Path:
        base = Path(self.tmp)
        path = base / f"{len(list(base.iterdir()))}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def setUp(self) -> None:
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_an_offer_may_not_declare_its_own_availability(self):
        cat = catalog()
        cat["offers"][0]["availability"] = "available"
        with self.assertRaises(SystemExit):
            self.run_gate(cat)

    def test_an_offer_may_not_declare_a_price(self):
        cat = catalog()
        cat["offers"][0]["price"] = 99
        with self.assertRaises(SystemExit):
            self.run_gate(cat)

    def test_an_unknown_capability_reference_fails_the_gate(self):
        with self.assertRaises(SystemExit):
            self.run_gate(catalog("cap-missing"))

    def test_an_archived_owner_fails_the_gate(self):
        reg = registry(supported(ownerRepository="Conxian/conxian-retired-tooling"))
        verify_module.CATALOG = self.write(catalog())
        verify_module.REGISTRY = self.write(reg)
        verify_module.REFERENCES = self.write({"repositories": {"Conxian/conxian-retired-tooling": {"state": "archived"}}})
        with self.assertRaises(SystemExit):
            verify_module.main()

    def test_the_gate_passes_a_fully_evidenced_offer(self):
        self.run_gate(catalog(), registry())

    def test_the_shipped_catalog_offers_only_what_is_operational(self):
        catalog_payload = json.loads(CATALOG.read_text("utf-8"))
        registry_payload = json.loads(REGISTRY.read_text("utf-8"))
        result = derive_module.derive(catalog_payload, registry_payload, NOW)
        supported_count = sum(
            1 for item in registry_payload["capabilities"] if item["disposition"].get("productionSupported")
        )
        self.assertEqual(supported_count, 0, "nothing is production-supported, so no supported-tier offer may sell")

        supported_available = [o["id"] for o in result["offers"] if o["tier"] == "supported" and o["availability"] == "available"]
        self.assertEqual(supported_available, [], "a supported-tier offer is available with nothing production-supported")

        available = [o["id"] for o in result["offers"] if o["availability"] == "available"]
        self.assertEqual(available, ["gateway-observability"], "only the operational-tier offer may be available")

        for offer in result["offers"]:
            if offer["availability"] == "unavailable":
                self.assertTrue(offer["blocking"], f"{offer['id']} hides why it is unavailable")


class TierTests(unittest.TestCase):
    def derive(self, offer_tier: str, state: str, **disposition) -> dict:
        cat = catalog()
        cat["offers"][0]["tier"] = offer_tier
        capability = supported(productionSupported=state == "production-supported", lifecycleState=state, **disposition)
        return derive_module.derive(cat, registry(capability), NOW)

    def test_a_healthy_capability_cannot_back_a_supported_tier_offer(self):
        result = self.derive("supported", "healthy")
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertIn("not-production-supported", [item["reason"] for item in result["offers"][0]["blocking"]])

    def test_a_healthy_capability_can_back_an_operational_tier_offer(self):
        result = self.derive("operational", "healthy")
        self.assertEqual(result["offers"][0]["availability"], "available")

    def test_a_known_capability_cannot_back_an_operational_tier_offer(self):
        result = self.derive("operational", "known")
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertIn("not-operational", [item["reason"] for item in result["offers"][0]["blocking"]])

    def test_an_operational_tier_still_demands_fresh_evidence(self):
        observed = (NOW - timedelta(days=3)).isoformat().replace("+00:00", "Z")
        result = self.derive("operational", "healthy", evidenceObservedAt=observed)
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.assertIn("evidence-stale", [item["reason"] for item in result["offers"][0]["blocking"]])

    def test_an_operational_tier_still_demands_provider_evidence(self):
        result = self.derive("operational", "healthy", evidence="code-presence")
        self.assertIn("evidence-class-insufficient", [item["reason"] for item in result["offers"][0]["blocking"]])

    def test_the_tier_is_reported_on_the_offer(self):
        result = self.derive("operational", "healthy")
        self.assertEqual(result["offers"][0]["tier"], "operational")


class OperationalGateTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, payload: dict) -> Path:
        base = Path(self.tmp)
        path = base / f"{len(list(base.iterdir()))}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def run_gate(self, cat: dict, reg: dict) -> None:
        verify_module.CATALOG = self.write(cat)
        verify_module.REGISTRY = self.write(reg)
        verify_module.REFERENCES = self.write({"repositories": {"Conxian/conxius-platform": {"state": "active"}}})
        verify_module.main()

    def test_an_operational_offer_may_not_require_a_write_capability(self):
        cat = catalog()
        cat["offers"][0]["tier"] = "operational"
        write_capability = supported(productionSupported=False, lifecycleState="healthy")
        write_capability["sideEffectClass"] = "write"
        with self.assertRaises(SystemExit):
            self.run_gate(cat, registry(write_capability))

    def test_an_operational_offer_may_require_a_read_capability(self):
        cat = catalog()
        cat["offers"][0]["tier"] = "operational"
        self.run_gate(cat, registry(supported(productionSupported=False, lifecycleState="healthy")))

    def test_an_unknown_tier_fails_the_gate(self):
        cat = catalog()
        cat["offers"][0]["tier"] = "premium"
        with self.assertRaises(SystemExit):
            self.run_gate(cat, registry())

    def test_a_supported_offer_derives_unavailable_on_a_healthy_capability(self):
        cat = catalog()
        cat["offers"][0]["tier"] = "supported"
        result = derive_module.derive(cat, registry(supported(productionSupported=False, lifecycleState="healthy")), NOW)
        self.assertEqual(result["offers"][0]["availability"], "unavailable")
        self.run_gate(cat, registry(supported(productionSupported=False, lifecycleState="healthy")))



class ArtifactDriftTest(unittest.TestCase):
    """A published artifact that disagrees with the derivation is a customer lie."""

    def setUp(self) -> None:
        self.derived = derive_module.derive(
            json.loads(CATALOG.read_text()), json.loads(REGISTRY.read_text())
        )

    def test_committed_artifact_matches_current_derivation(self) -> None:
        artifact_module.check(self.derived, artifact_module.ARTIFACT)

    def test_observed_at_alone_does_not_count_as_drift(self) -> None:
        published = json.loads(artifact_module.ARTIFACT.read_text())
        published["observedAt"] = "1999-01-01T00:00:00Z"
        artifact_module.check(self.derived, _write(published))

    def test_promoting_an_offer_in_the_artifact_is_rejected(self) -> None:
        published = json.loads(artifact_module.ARTIFACT.read_text())
        target = next(o for o in published["offers"] if o["availability"] == "unavailable")
        target["availability"] = "available"
        with self.assertRaises(SystemExit) as caught:
            artifact_module.check(self.derived, _write(published))
        self.assertEqual(caught.exception.code, 1)

    def test_dropping_an_offer_from_the_artifact_is_rejected(self) -> None:
        published = json.loads(artifact_module.ARTIFACT.read_text())
        published["offers"] = published["offers"][1:]
        with self.assertRaises(SystemExit) as caught:
            artifact_module.check(self.derived, _write(published))
        self.assertEqual(caught.exception.code, 1)

    def test_missing_artifact_is_rejected(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            artifact_module.check(self.derived, Path("/nonexistent/derived-offers.json"))
        self.assertEqual(caught.exception.code, 1)

    def test_malformed_artifact_is_rejected(self) -> None:
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bad = tmp / "derived-offers.json"
        bad.write_text("{not json")
        with self.assertRaises(SystemExit) as caught:
            artifact_module.check(self.derived, bad)
        self.assertEqual(caught.exception.code, 1)


def _write(payload: dict) -> Path:
    tmp = Path(tempfile.mkdtemp())
    path = tmp / "derived-offers.json"
    path.write_text(json.dumps(payload))
    return path


if __name__ == "__main__":
    unittest.main()

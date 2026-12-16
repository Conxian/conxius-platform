"""Tests for the crypto rail gate and probe.

The gate is the only thing stopping "we take Lightning payments" from being asserted
without a measurement, so every violation class it claims to catch is exercised
against a real temporary file. The probe is exercised against a real HTTP server, so
the classification is proven by an actual response rather than a mocked client.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gate = load("verify_crypto_rail", "scripts/verify_crypto_rail.py")
PROBE = ROOT / "scripts/crypto_rail_probe.py"


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def production_disarmed() -> dict:
    return {
        "id": "production-1",
        "observedAt": iso(datetime.now(timezone.utc) - timedelta(minutes=5)),
        "environment": "production",
        "deployment": "https://api.example.test",
        "baseUrl": "https://api.example.test",
        "discovery": {"l402": 503, "x402": 503},
        "backend": {"provider": "unknown", "state": "unknown"},
        "probe": {"route": "GET /api/v1/health", "httpStatus": 503, "errorCode": "upstream-unavailable"},
        "settlement": {"qualified": False},
        "reasons": ["origin unreachable"],
    }


def local_armed() -> dict:
    return {
        "id": "local-1",
        "observedAt": iso(datetime.now(timezone.utc) - timedelta(minutes=4)),
        "environment": "local",
        "deployment": "container",
        "baseUrl": "http://127.0.0.1:3000",
        "discovery": {"l402": 200, "x402": 200},
        "backend": {"provider": "nwc", "state": "armed"},
        "probe": {"route": "POST /api/v1/settle", "httpStatus": 504, "errorCode": "lightning_backend_timeout"},
        "settlement": {"qualified": False},
        "reasons": ["relay unreachable, invoice not issued"],
    }


def base_document() -> dict:
    return {
        "contractVersion": "1.0.0",
        "canonicalRail": "l402",
        "deprecatedRails": ["x402"],
        "requiredEnvironment": {
            "boot": ["API_TOKEN", "OFFLINE_QUEUE_SECRET", "SETTLEMENT_INGRESS_SECRET"],
            "lightning": ["NWC_URI"],
            "lightningAlternatives": ["STRIKE_API_KEY"],
        },
        "maxArmedEvidenceAgeSeconds": 604800,
        "observations": [production_disarmed(), local_armed()],
        "disposition": "unavailable",
    }


class GateTests(unittest.TestCase):
    def run_gate(self, document: dict | None, raw: str | None = None) -> int:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            if raw is not None:
                path.write_text(raw, encoding="utf-8")
            elif document is not None:
                path.write_text(json.dumps(document), encoding="utf-8")
            gate.EVIDENCE = path
            gate.failures = []
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return gate.main()

    def assertFails(self, document: dict | None, needle: str, raw: str | None = None) -> None:
        self.assertEqual(self.run_gate(document, raw=raw), 1, f"expected failure mentioning {needle!r}")
        self.assertTrue(
            any(needle in failure for failure in gate.failures),
            f"{needle!r} not among failures: {gate.failures}",
        )

    def test_truthful_disarmed_evidence_passes(self) -> None:
        self.assertEqual(self.run_gate(base_document()), 0, gate.failures)

    def test_missing_evidence_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            gate.EVIDENCE = Path(directory) / "absent.json"
            gate.failures = []
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(gate.main(), 1)

    def test_wallet_uri_in_evidence_is_refused(self) -> None:
        raw = json.dumps(base_document()).replace(
            "container", "nostr+walletconnect://abc?relay=wss%3A%2F%2Fr&secret=def"
        )
        self.assertFails(None, "wallet-connect URI", raw=raw)

    def test_armed_claim_backed_by_refusal_fails(self) -> None:
        document = base_document()
        document["observations"][1]["probe"] = {
            "route": "POST /api/v1/settle",
            "httpStatus": 503,
            "errorCode": "lightning_backend_unavailable",
        }
        self.assertFails(document, "claims armed but the probe returned 503")

    def test_disarmed_claim_without_refusal_fails(self) -> None:
        document = base_document()
        document["observations"][0]["probe"] = {"route": "GET /health", "httpStatus": 200, "errorCode": None}
        document["observations"][0]["backend"] = {"provider": "fail-closed", "state": "disarmed"}
        self.assertFails(document, "claims disarmed")

    def test_disposition_must_match_latest_production(self) -> None:
        document = base_document()
        document["disposition"] = "armed-unqualified"
        self.assertFails(document, "contradicts the latest production observation")

    def test_qualified_requires_verified_preimage(self) -> None:
        document = base_document()
        production = document["observations"][0]
        production["backend"] = {"provider": "nwc", "state": "armed"}
        production["discovery"] = {"l402": 200, "x402": 200}
        production["probe"] = {"route": "POST /api/v1/settle", "httpStatus": 402, "errorCode": None}
        production["settlement"] = {"qualified": True}
        document["disposition"] = "qualified"
        self.assertFails(document, "preimageVerified")

    def test_stale_qualified_claim_fails(self) -> None:
        document = base_document()
        production = document["observations"][0]
        production["backend"] = {"provider": "nwc", "state": "armed"}
        production["discovery"] = {"l402": 200, "x402": 200}
        production["probe"] = {"route": "POST /api/v1/settle", "httpStatus": 402, "errorCode": None}
        production["settlement"] = {"qualified": True, "preimageVerified": True}
        production["observedAt"] = iso(datetime.now(timezone.utc) - timedelta(days=30))
        document["disposition"] = "qualified"
        self.assertFails(document, "beyond maxArmedEvidenceAgeSeconds")

    def test_fresh_qualified_claim_passes(self) -> None:
        document = base_document()
        production = document["observations"][0]
        production["backend"] = {"provider": "nwc", "state": "armed"}
        production["discovery"] = {"l402": 200, "x402": 200}
        production["probe"] = {"route": "POST /api/v1/settle", "httpStatus": 402, "errorCode": None}
        production["settlement"] = {"qualified": True, "preimageVerified": True}
        document["disposition"] = "qualified"
        self.assertEqual(self.run_gate(document), 0, gate.failures)

    def test_boot_secrets_must_match_the_measured_contract(self) -> None:
        document = base_document()
        document["requiredEnvironment"]["boot"] = ["API_TOKEN"]
        self.assertFails(document, "requiredEnvironment.boot")

    def test_canonical_rail_must_be_l402(self) -> None:
        document = base_document()
        document["canonicalRail"] = "x402"
        self.assertFails(document, "canonicalRail must be 'l402'")

    def test_rail_must_be_demonstrated_serving(self) -> None:
        document = base_document()
        for observation in document["observations"]:
            observation["discovery"] = {"l402": 503, "x402": 503}
        self.assertFails(document, "never demonstrated")

    def test_production_observation_is_required(self) -> None:
        document = base_document()
        document["observations"] = [local_armed()]
        self.assertFails(document, "no production observation")


class _Handler(BaseHTTPRequestHandler):
    behaviour = "disarmed"

    def log_message(self, *args) -> None:  # noqa: D401 - silence the test server
        return

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/.well-known/l402", "/.well-known/x402"):
            self._send(200, {"canonical": True})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if _Handler.behaviour == "disarmed":
            self._send(503, {"code": "lightning_backend_unavailable"})
        elif _Handler.behaviour == "timeout":
            self._send(504, {"code": "lightning_backend_timeout"})
        elif _Handler.behaviour == "unauthenticated":
            self._send(401, {"error": "unauthorized"})
        else:
            self._send(400, {"error": "bad request"})


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def run_probe(self, behaviour: str, *extra: str) -> subprocess.CompletedProcess:
        _Handler.behaviour = behaviour
        return subprocess.run(
            [sys.executable, str(PROBE), "--base-url", self.base, *extra],
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_disarmed_deployment_is_classified_disarmed(self) -> None:
        result = self.run_probe("disarmed", "--api-token", "t")
        self.assertEqual(result.returncode, 0, result.stderr)
        observation = json.loads(result.stdout)
        self.assertEqual(observation["backend"]["state"], "disarmed")
        self.assertEqual(observation["probe"]["errorCode"], "lightning_backend_unavailable")
        self.assertFalse(observation["settlement"]["qualified"])
        self.assertEqual(observation["discovery"], {"l402": 200, "x402": 200})

    def test_backend_timeout_is_classified_armed(self) -> None:
        result = self.run_probe("timeout", "--api-token", "t")
        self.assertEqual(result.returncode, 0, result.stderr)
        observation = json.loads(result.stdout)
        self.assertEqual(observation["backend"]["state"], "armed")
        self.assertEqual(observation["probe"]["httpStatus"], 504)
        self.assertFalse(observation["settlement"]["qualified"])

    def test_missing_token_is_indeterminate_not_armed(self) -> None:
        result = self.run_probe("unauthenticated")
        self.assertEqual(result.returncode, 2, "an unauthenticated probe must refuse to guess")
        self.assertIn("authentication precedes the payment challenge", result.stderr)

    def test_rejected_request_is_indeterminate(self) -> None:
        result = self.run_probe("rejected", "--api-token", "t")
        self.assertEqual(result.returncode, 2, "a 400 does not prove a backend is armed")


if __name__ == "__main__":
    unittest.main()

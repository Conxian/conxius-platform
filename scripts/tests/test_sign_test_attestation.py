"""Trust-root, expiry, revocation, and tamper tests for the attestation verifier."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/sign_test_attestation.py"
spec = importlib.util.spec_from_file_location("sign_test_attestation_under_test", SCRIPT)
assert spec and spec.loader
signer = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = signer
spec.loader.exec_module(signer)

SCHEMA = "conxian.test-attestation.v1"
KEY_ID = "test-key"


def _run(argv: list[str]) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        code = signer.main(argv)
    return code, output.getvalue()


def _private_hex(key: Ed25519PrivateKey) -> str:
    return key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex()


def _trust_root(
    path: Path,
    public: str,
    *,
    key_id: str = KEY_ID,
    status: str = "active",
    purpose: list[str] | None = None,
    valid_until: str = "2099-01-01T00:00:00Z",
    public_override: str | None = None,
) -> None:
    path.write_text(
        json.dumps(
            {
                "schema": "conxian.attestation-trust-root.v1",
                "keys": [
                    {
                        "keyId": key_id,
                        "publicKeyHex": public_override or public,
                        "algorithm": "ed25519",
                        "purpose": purpose or [SCHEMA],
                        "status": status,
                        "valid_until_utc": valid_until,
                    }
                ],
            }
        )
    )


class AttestationTrustRootTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.subject = self.root / "subject.txt"
        self.subject.write_text("test subject\n", encoding="utf-8")
        self.payload = self.root / "payload.json"
        self.payload.write_text(
            json.dumps(
                {
                    "schema": SCHEMA,
                    "subject": {
                        "repo": "Conxian/test",
                        "commit": "a" * 40,
                        "files": {"subject.txt": hashlib.sha256(self.subject.read_bytes()).hexdigest()},
                    },
                    "execution": {"result": "pass", "tests_total": 1},
                }
            )
        )
        self.key = Ed25519PrivateKey.generate()
        self.key_file = self.root / "key.hex"
        self.key_file.write_text(_private_hex(self.key))
        self.public = signer.public_hex(self.key)
        self.attestation = self.root / "attestation.json"
        code, output = _run(
            [
                "sign",
                "--payload",
                str(self.payload),
                "--key-file",
                str(self.key_file),
                "--key-id",
                KEY_ID,
                "--out",
                str(self.attestation),
            ]
        )
        self.assertEqual(code, 0, output)
        self.trust = self.root / "trust.json"
        _trust_root(self.trust, self.public)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _verify(self, *, trust: Path | None = None) -> tuple[int, str]:
        argv = ["verify", "--attestation", str(self.attestation), "--subject-root", str(self.root)]
        if trust is not None:
            argv += ["--trust-root", str(trust)]
        return _run(argv)

    def test_valid_with_trust_root(self) -> None:
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 0, output)
        self.assertIn("VALID", output)

    def test_backward_compatible_without_trust_root(self) -> None:
        code, output = self._verify()
        self.assertEqual(code, 0, output)

    def test_unknown_key_rejected(self) -> None:
        other = Ed25519PrivateKey.generate()
        _trust_root(self.trust, signer.public_hex(other), key_id="different-key")
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("not in trust root", output)

    def test_revoked_key_rejected(self) -> None:
        _trust_root(self.trust, self.public, status="revoked")
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("key status is revoked", output)

    def test_expired_key_rejected(self) -> None:
        _trust_root(self.trust, self.public, valid_until="2000-01-01T00:00:00Z")
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("key expired", output)

    def test_purpose_mismatch_rejected(self) -> None:
        _trust_root(self.trust, self.public, purpose=["other.schema"])
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("not authorized for schema", output)

    def test_public_key_mismatch_rejected(self) -> None:
        other = Ed25519PrivateKey.generate()
        _trust_root(self.trust, self.public, public_override=signer.public_hex(other))
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("does not match trust root", output)

    def test_subject_hash_mismatch_rejected(self) -> None:
        self.subject.write_text("changed\n", encoding="utf-8")
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("subject hash mismatch", output)

    def test_tampered_payload_rejected(self) -> None:
        data = json.loads(self.attestation.read_text())
        data["execution"]["tests_total"] = 99
        self.attestation.write_text(json.dumps(data))
        code, output = self._verify(trust=self.trust)
        self.assertEqual(code, 1, output)
        self.assertIn("payload digest mismatch", output)


if __name__ == "__main__":
    unittest.main()

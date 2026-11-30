#!/usr/bin/env python3
"""Sign a provider capability manifest with a real Ed25519 key.

The signature covers ``binding.capabilityDigest``, which is a digest over the
canonicalised capability list. Signing therefore commits to the capability set
and nothing else, so a manifest cannot be edited without invalidating it.

The private key is supplied by the operator and never written to the repository.
The verifier only needs the public half, which lives in
``platform/provider-trust-roots.json``.

Usage:
    sign_provider_manifest.py --key-file KEY.hex --key-id ID [--manifest PATH]

With no ``--manifest`` the script prints the public key and exits, which is the
step needed before a trust root exists.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_provider_capabilities.py"

_spec = importlib.util.spec_from_file_location("verify_provider_capabilities", VERIFIER)
assert _spec and _spec.loader
verifier = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verifier)


def public_key_hex(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return raw.hex()


def sign_manifest(manifest: dict, private_key: Ed25519PrivateKey, key_id: str) -> dict:
    capabilities = manifest["capabilities"]
    digest = verifier.capability_digest(capabilities)
    manifest["binding"]["capabilityDigest"] = digest
    signature = private_key.sign(digest.encode("utf-8"))
    manifest["signature"] = {"keyId": key_id, "algorithm": "ed25519", "signature": signature.hex()}
    return manifest


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", help="path to a 64-hex-character Ed25519 private key")
    parser.add_argument("--key-id", help="key identifier recorded in the manifest")
    parser.add_argument("--manifest", help="manifest to sign in place")
    parser.add_argument("--generate", action="store_true", help="generate a key and print both halves")
    args = parser.parse_args(argv)

    if args.generate:
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex()
        print(json.dumps({"privateKeyHex": raw, "publicKeyHex": public_key_hex(key)}, indent=2))
        return 0

    if not args.key_file:
        print("sign_provider_manifest: --key-file is required unless --generate is used", file=sys.stderr)
        return 2
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(Path(args.key_file).read_text().strip()))
    print(f"publicKeyHex: {public_key_hex(key)}")

    if not args.manifest:
        return 0
    if not args.key_id:
        print("sign_provider_manifest: --key-id is required when signing a manifest", file=sys.stderr)
        return 2

    path = Path(args.manifest)
    manifest = json.loads(path.read_text())
    signed = sign_manifest(manifest, key, args.key_id)
    path.write_text(json.dumps(signed, indent=2) + "\n")
    print(f"signed {path} with keyId {args.key_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

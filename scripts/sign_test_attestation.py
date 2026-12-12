#!/usr/bin/env python3
"""Sign and verify Conxian test attestations with Ed25519.

The signed payload is the attestation with its ``signature`` field removed. The
signature covers ``SHA-256(canonical(payload))`` as lowercase hex, matching the
convention in ``sign_provider_manifest.py``.

Commands:
    generate-key --private-out P --public-out P
    sign --payload P --key-file K --key-id ID --out P
    verify --attestation P [--subject-root DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def payload_digest(payload: dict) -> str:
    return hashlib.sha256(canonical(payload)).hexdigest()


def public_hex(key: Ed25519PrivateKey) -> str:
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def strip_signature(attestation: dict) -> dict:
    return {key: value for key, value in attestation.items() if key != "signature"}


def cmd_generate_key(args: argparse.Namespace) -> int:
    key = Ed25519PrivateKey.generate()
    private_path = Path(args.private_out)
    private_path.write_text(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex())
    private_path.chmod(0o600)
    Path(args.public_out).write_text(public_hex(key) + "\n")
    print(f"publicKeyHex: {public_hex(key)}")
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    payload = json.loads(Path(args.payload).read_text())
    if "signature" in payload:
        print("payload already contains a signature", file=sys.stderr)
        return 2
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(Path(args.key_file).read_text().strip()))
    digest = payload_digest(payload)
    signed = {
        **payload,
        "signature": {
            "keyId": args.key_id,
            "algorithm": "ed25519",
            "publicKeyHex": public_hex(key),
            "payloadSha256": digest,
            "signature": key.sign(digest.encode("utf-8")).hex(),
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(signed, indent=2) + "\n")
    print(f"signed {out} (key {args.key_id}, digest {digest})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    attestation = json.loads(Path(args.attestation).read_text())
    signature = attestation.get("signature") or {}
    payload = strip_signature(attestation)
    digest = payload_digest(payload)
    problems: list[str] = []

    if signature.get("payloadSha256") != digest:
        problems.append("payload digest mismatch")
    try:
        public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(signature["publicKeyHex"]))
        public_key.verify(bytes.fromhex(signature["signature"]), digest.encode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - report any verification failure
        problems.append(f"signature invalid: {exc}")

    if args.subject_root:
        root = Path(args.subject_root)
        for relative, expected in (payload.get("subject", {}).get("files") or {}).items():
            path = root / relative
            if not path.is_file():
                problems.append(f"missing subject file: {relative}")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                problems.append(f"subject hash mismatch: {relative}")

    if problems:
        print("INVALID")
        for problem in problems:
            print(f" - {problem}")
        return 1
    print("VALID")
    print(f"keyId: {signature.get('keyId')}")
    print(f"publicKeyHex: {signature.get('publicKeyHex')}")
    print(f"payloadSha256: {digest}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate-key")
    gen.add_argument("--private-out", required=True)
    gen.add_argument("--public-out", required=True)
    gen.set_defaults(func=cmd_generate_key)

    sign = sub.add_parser("sign")
    sign.add_argument("--payload", required=True)
    sign.add_argument("--key-file", required=True)
    sign.add_argument("--key-id", required=True)
    sign.add_argument("--out", required=True)
    sign.set_defaults(func=cmd_sign)

    verify = sub.add_parser("verify")
    verify.add_argument("--attestation", required=True)
    verify.add_argument("--subject-root")
    verify.set_defaults(func=cmd_verify)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Feed the knowledge store from verifier evidence, so state lives in one place.

The problem this solves: `verify_crypto_rail.py` knows the rail is unavailable, and
`verify_vault_read_sop.py` knows the vault cannot decrypt, but neither fact reaches
`.knowledge-store.json`. The disposition therefore lived only in a script nobody reads,
and every session re-derived it from source.

This ingests the machine-readable evidence those verifiers already depend on, using
stable entry ids so a re-run supersedes rather than appends:

    platform/crypto-rail.evidence.json  -> metric:crypto-rail-disposition
    platform/vault-keys.json            -> metric:vault-operability
    platform/revenue-path.json          -> gap:unarmed-revenue-rail

Run after changing any of those files:

    python3 scripts/kb/ingest_verifiers.py
    python3 scripts/kb/validate_store.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / ".knowledge-store.json"
CRYPTO = ROOT / "platform/crypto-rail.evidence.json"
VAULT = ROOT / "platform/vault-keys.json"
REVENUE = ROOT / "platform/revenue-path.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_entries(crypto: dict, vault: dict, revenue: dict, stamp: str) -> dict:
    disposition = crypto.get("disposition", "unknown")
    observations = crypto.get("observations") or []
    canonical = crypto.get("canonicalRail", "unknown")
    armed = [o for o in observations if str(o.get("state", "")).lower() == "armed"]
    env = crypto.get("requiredEnvironment") or {}

    entries: dict[str, dict] = {}

    entries["metric:crypto-rail-disposition"] = {
        "id": "metric:crypto-rail-disposition",
        "category": "metric",
        "source": "synthesis",
        "data": {
            "type": "crypto-rail-disposition",
            "disposition": disposition,
            "canonicalRail": canonical,
            "deprecatedRails": crypto.get("deprecatedRails") or [],
            "observationCount": len(observations),
            "armedObservations": len(armed),
            "latestObservation": (observations[-1].get("id") if observations else None),
            "lightningEnvironment": env.get("lightning") or [],
            "sellableWhen": "a production payment preimage is verified",
            "notMeasured": "a settled payment; no production preimage is recorded",
        },
        "confidence": 0.95,
        "lastUpdated": stamp,
        "tags": ["crypto", "l402", "lightning", "rail"],
        "evidence": [
            "platform/crypto-rail.evidence.json",
            f"disposition={disposition}",
            f"{len(observations)} observation(s), {len(armed)} armed",
        ],
    }

    vault_operable = bool(vault.get("vault", {}).get("operable"))
    keys = vault.get("keys") or []
    secrets = [k for k in keys if k.get("kind") == "secret"]
    config = [k for k in keys if k.get("kind") == "config"]
    entries["metric:vault-operability"] = {
        "id": "metric:vault-operability",
        "category": "metric",
        "source": "synthesis",
        "data": {
            "type": "vault-operability",
            "operable": vault_operable,
            "backend": vault.get("vault", {}).get("backend"),
            "keysCovered": len(keys),
            "secretKeys": len(secrets),
            "configKeys": len(config),
            "prerequisite": vault.get("vault", {}).get("prerequisite"),
            "notMeasured": "decryption; no encrypted file exists behind the declared paths",
        },
        "confidence": 0.95,
        "lastUpdated": stamp,
        "tags": ["vault", "sops", "secrets"],
        "evidence": [
            "platform/vault-keys.json",
            f"operable={vault_operable}",
            f"{len(keys)} keys ({len(secrets)} secret, {len(config)} config)",
        ],
    }

    surfaces = revenue.get("surfaces") or []
    sellable = [s for s in surfaces if s.get("sellable")]
    entries["gap:unarmed-revenue-rail"] = {
        "id": "gap:unarmed-revenue-rail",
        "category": "gap",
        "source": "synthesis",
        "data": {
            "type": "unarmed-revenue-rail",
            "surfaces": len(surfaces),
            "sellableSurfaces": len(sellable),
            "blocked": [
                {
                    "id": s.get("id"),
                    "rail": s.get("rail"),
                    "reason": s.get("reason"),
                    "requires": s.get("requires"),
                }
                for s in surfaces
                if not s.get("sellable")
            ],
            "measured": "count of surfaces declared sellable in platform/revenue-path.json",
            "notMeasured": "willingness to pay; no customer is recorded anywhere in the estate",
        },
        "confidence": 0.9,
        "lastUpdated": stamp,
        "tags": ["revenue", "billing", "gap", "rail"],
        "evidence": [
            "platform/revenue-path.json",
            f"{len(surfaces)} surface(s), {len(sellable)} sellable",
        ],
    }

    return entries


def main() -> int:
    for path in (CRYPTO, VAULT, REVENUE):
        if not path.exists():
            print(f"kb-ingest: missing {path.relative_to(ROOT)}", file=sys.stderr)
            return 1

    store = load(STORE)
    entries = store.setdefault("entries", {})
    relationships = store.setdefault("relationships", {})

    stamp = now_iso()
    fresh = build_entries(load(CRYPTO), load(VAULT), load(REVENUE), stamp)

    added, updated = [], []
    for key, entry in fresh.items():
        (updated if key in entries else added).append(key)
        entries[key] = entry

    relationships.setdefault("metric:crypto-rail-disposition", []).append(
        "gap:unarmed-revenue-rail"
    )
    relationships.setdefault("gap:unarmed-revenue-rail", []).append(
        "metric:crypto-rail-disposition"
    )
    for source, targets in relationships.items():
        relationships[source] = sorted(set(targets))

    store["lastSync"] = stamp
    # ensure_ascii=False keeps existing non-ASCII text (em dashes in commit
    # messages) byte-identical, so a re-run only adds entries instead of
    # escaping every string in the file.
    STORE.write_text(
        json.dumps(store, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"kb-ingest: {len(fresh)} entr(ies) from verifier evidence "
        f"({len(added)} added, {len(updated)} superseded); lastSync={stamp}"
    )
    for key in fresh:
        print(f"  {key}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

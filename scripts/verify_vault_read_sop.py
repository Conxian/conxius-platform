#!/usr/bin/env python3
"""Fail-closed check that every required key has a Vault read path or a stated source.

The rule this enforces: a key the platform marks required must never be invented,
hardcoded, or left to a reader's memory. It is either a secret with a documented read
path, or explicitly classified as non-secret configuration.

Run: python3 scripts/verify_vault_read_sop.py
Exit: 0 clean, 1 violation.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "platform" / "vault-keys.json"
SOP = ROOT / "docs" / "operations" / "VAULT_READ_SOP_2026.md"
SCHEMAS = {
    "development": ROOT / ".env.schema",
    "production": ROOT / ".env.production.schema",
}
REQUIRED_KEY_RE = re.compile(r"^([A-Z][A-Z0-9_]*)=$")
VALID_KINDS = {"secret", "config"}


def required_keys() -> dict[str, set[str]]:
    """Map each required key to the environments that require it."""
    found: dict[str, set[str]] = {}
    for env, path in SCHEMAS.items():
        if not path.exists():
            raise SystemExit(f"missing schema: {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            match = REQUIRED_KEY_RE.match(line.strip())
            if match:
                found.setdefault(match.group(1), set()).add(env)
    return found


def verify() -> list[str]:
    errors: list[str] = []
    if not INVENTORY.exists():
        return [f"missing inventory: {INVENTORY.relative_to(ROOT)}"]
    if not SOP.exists():
        return [f"missing SOP: {SOP.relative_to(ROOT)}"]

    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    vault = inventory.get("vault") or {}
    entries = {entry.get("key"): entry for entry in inventory.get("keys", [])}
    required = required_keys()

    missing = sorted(set(required) - set(entries))
    if missing:
        errors.append("required keys with no Vault read SOP entry: " + ", ".join(missing))

    extra = sorted(set(entries) - set(required))
    if extra:
        errors.append("SOP entries for keys no longer required (drift): " + ", ".join(extra))

    scope = vault.get("scope")
    for key, entry in sorted(entries.items()):
        kind = entry.get("kind")
        if kind not in VALID_KINDS:
            errors.append(f"{key}: kind must be one of {sorted(VALID_KINDS)}, got {kind!r}")
            continue

        envs = set(entry.get("envs") or [])
        if not envs:
            errors.append(f"{key}: envs must not be empty")
        required_in = required.get(key, set())
        absent = sorted(required_in - envs)
        if absent:
            errors.append(f"{key}: required in {absent} but envs omits it")
        bogus = sorted(envs - set(SCHEMAS))
        if bogus:
            errors.append(f"{key}: unknown environment(s) {bogus}")

        if kind == "secret":
            sops_file = entry.get("sopsFile")
            if not sops_file:
                errors.append(f"{key}: secret with no sopsFile")
            elif scope and not re.search(scope, sops_file):
                errors.append(f"{key}: sopsFile {sops_file!r} is outside the vault scope {scope!r}")
            if entry.get("extract") != key:
                errors.append(f"{key}: extract must equal the key name, got {entry.get('extract')!r}")
        else:
            if not (entry.get("source") or "").strip():
                errors.append(f"{key}: config entry must state its source")
            if entry.get("sopsFile"):
                errors.append(f"{key}: config entry must not claim a Vault read path")

    # The prose must not drift from the inventory, and an inoperable vault must say so.
    sop_text = SOP.read_text(encoding="utf-8")
    undocumented = [key for key in entries if key not in sop_text]
    if undocumented:
        errors.append("keys in the inventory but absent from the SOP prose: " + ", ".join(sorted(undocumented)))

    if vault.get("operable") is False:
        if not (vault.get("prerequisite") or "").strip():
            errors.append("vault is marked inoperable but records no prerequisite")
        elif vault["prerequisite"] not in sop_text:
            errors.append("SOP prose must state the vault prerequisite verbatim while the vault is inoperable")

    return errors


def main() -> int:
    errors = verify()
    if errors:
        print("Vault read SOP check FAILED")
        for error in errors:
            print(f"  - {error}")
        return 1
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    secrets = [entry for entry in inventory["keys"] if entry["kind"] == "secret"]
    config = [entry for entry in inventory["keys"] if entry["kind"] == "config"]
    state = "operable" if inventory["vault"].get("operable") else "INOPERABLE (fail-closed)"
    print(
        f"Vault read SOP check PASSED: {len(inventory['keys'])} required keys covered "
        f"({len(secrets)} secret, {len(config)} config); vault backend {state}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

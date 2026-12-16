"""Tests for the Vault read SOP gate.

The gate is the only thing stopping a required key from being invented or hardcoded, so
each violation class it claims to catch is exercised here against a real temporary tree.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "verify_vault_read_sop", ROOT / "scripts" / "verify_vault_read_sop.py"
)
assert spec and spec.loader
vault_sop = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = vault_sop
spec.loader.exec_module(vault_sop)

PREREQ = "Set a real age or pgp recipient in .sops.yaml and commit at least one encrypted nixos/secrets/<env>.enc.yaml."


def secret_entry(key: str, **overrides) -> dict:
    entry = {
        "key": key,
        "kind": "secret",
        "envs": ["development", "production"],
        "sopsFile": "nixos/secrets/production.enc.yaml",
        "extract": key,
    }
    entry.update(overrides)
    return entry


def config_entry(key: str, **overrides) -> dict:
    entry = {
        "key": key,
        "kind": "config",
        "envs": ["development", "production"],
        "source": "Not a credential.",
    }
    entry.update(overrides)
    return entry


class VaultReadSopGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="vault-sop-"))
        (self.tmp / "docs" / "operations").mkdir(parents=True)
        (self.tmp / "platform").mkdir(parents=True)

    def build(self, keys: list[dict], sop_text: str, dev: list[str], prod: list[str] | None = None):
        prod = dev if prod is None else prod
        (self.tmp / ".env.schema").write_text("".join(f"{k}=\n" for k in dev), encoding="utf-8")
        (self.tmp / ".env.production.schema").write_text(
            "".join(f"{k}=\n" for k in prod), encoding="utf-8"
        )
        inventory = {
            "vault": {
                "backend": "sops",
                "operable": False,
                "reason": "no recipients",
                "prerequisite": PREREQ,
                "scope": r"nixos/secrets/.*",
            },
            "keys": keys,
        }
        (self.tmp / "platform" / "vault-keys.json").write_text(json.dumps(inventory), encoding="utf-8")
        sop = self.tmp / "docs" / "operations" / "VAULT_READ_SOP_2026.md"
        sop.write_text(sop_text, encoding="utf-8")

        vault_sop.ROOT = self.tmp
        vault_sop.INVENTORY = self.tmp / "platform" / "vault-keys.json"
        vault_sop.SOP = sop
        vault_sop.SCHEMAS = {
            "development": self.tmp / ".env.schema",
            "production": self.tmp / ".env.production.schema",
        }
        return vault_sop.verify()

    def sop_text(self, *keys: str) -> str:
        return PREREQ + "\n\n" + "\n".join(f"- `{key}`" for key in keys)

    def test_clean_inventory_passes(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET"), config_entry("GCP_REGION")],
            self.sop_text("GATEWAY_JWT_SECRET", "GCP_REGION"),
            ["GATEWAY_JWT_SECRET", "GCP_REGION"],
        )
        self.assertEqual(errors, [])

    def test_required_key_without_entry_fails(self) -> None:
        errors = self.build([secret_entry("GATEWAY_JWT_SECRET")], self.sop_text("GATEWAY_JWT_SECRET"), ["GATEWAY_JWT_SECRET", "NEW_SECRET"])
        self.assertTrue(any("NEW_SECRET" in e for e in errors), errors)

    def test_entry_for_unrequired_key_fails(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET"), secret_entry("RETIRED_KEY")],
            self.sop_text("GATEWAY_JWT_SECRET", "RETIRED_KEY"),
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("drift" in e and "RETIRED_KEY" in e for e in errors), errors)

    def test_secret_without_sops_file_fails(self) -> None:
        entry = secret_entry("GATEWAY_JWT_SECRET")
        del entry["sopsFile"]
        errors = self.build([entry], self.sop_text("GATEWAY_JWT_SECRET"), ["GATEWAY_JWT_SECRET"])
        self.assertTrue(any("no sopsFile" in e for e in errors), errors)

    def test_secret_outside_vault_scope_fails(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET", sopsFile="deploy/plain.yaml")],
            self.sop_text("GATEWAY_JWT_SECRET"),
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("outside the vault scope" in e for e in errors), errors)

    def test_secret_extract_must_match_key(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET", extract="OTHER")],
            self.sop_text("GATEWAY_JWT_SECRET"),
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("extract must equal" in e for e in errors), errors)

    def test_config_claiming_a_vault_path_fails(self) -> None:
        errors = self.build(
            [config_entry("GCP_REGION", sopsFile="nixos/secrets/production.enc.yaml")],
            self.sop_text("GCP_REGION"),
            ["GCP_REGION"],
        )
        self.assertTrue(any("must not claim a Vault read path" in e for e in errors), errors)

    def test_config_without_source_fails(self) -> None:
        errors = self.build(
            [config_entry("GCP_REGION", source="  ")],
            self.sop_text("GCP_REGION"),
            ["GCP_REGION"],
        )
        self.assertTrue(any("must state its source" in e for e in errors), errors)

    def test_key_missing_from_sop_prose_fails(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET")],
            self.sop_text("SOMETHING_ELSE"),
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("absent from the SOP prose" in e for e in errors), errors)

    def test_env_mismatch_fails(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET", envs=["production"])],
            self.sop_text("GATEWAY_JWT_SECRET"),
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("envs omits it" in e for e in errors), errors)

    def test_inoperable_vault_must_state_prerequisite(self) -> None:
        errors = self.build(
            [secret_entry("GATEWAY_JWT_SECRET")],
            "- `GATEWAY_JWT_SECRET` with no prerequisite line",
            ["GATEWAY_JWT_SECRET"],
        )
        self.assertTrue(any("prerequisite" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()

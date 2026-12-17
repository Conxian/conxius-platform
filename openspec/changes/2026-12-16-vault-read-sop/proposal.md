# Required keys must have a Vault read path, not a remembered value

## Problem

The platform marks 24 keys required by leaving them empty in `.env.schema` and
`.env.production.schema`. Nothing bound any of them to a way of obtaining the value:

- `scripts/provision-secrets.sh` never reads a vault. It copies the schema to an env file and
  prompts for or generates the missing values.
- `.sops.yaml` scopes `creation_rules` to `nixos/secrets/.*`, but its `age_key` and `pgp`
  recipients are still commented out, so `sops -d` has no key to decrypt with.
- No document said which required keys are secrets and which are merely configuration.

The practical consequence is that a required key had no correct way to be supplied. The
available options were to paste a value into `.env`, invent one, or ask a person who remembers
it. Every one of those is how a credential ends up committed.

The gateway demonstrated the same failure mode from the other direction on 2026-12-16: the
acceptance harness printed the first 14 characters of a live API key and SHA-256'd it, and
CodeQL raised two high alerts (116, 117) that were merged into `staged` because `CodeQL` is not
a required status check there.

## What changed

- `platform/vault-keys.json` classifies every required key as `secret` (16) or `config` (8),
  with a Vault path and consumer for each secret, and records the two local-harness fixtures
  that are deliberately not keys.
- `docs/operations/VAULT_READ_SOP_2026.md` carries the read procedure, the handling rules
  (never echo, never write to disk, never put a value on a command line), and the fail-closed
  behaviour.
- `scripts/verify_vault_read_sop.py` fails CI when a required key has no entry, when an entry
  outlives its key, when a secret names a path outside the vault scope, when `extract` differs
  from the key, when a config entry claims a Vault path or states no source, when the SOP prose
  omits a key, and when an inoperable vault does not state its prerequisite verbatim.
- Wired as `check:vault-read-sop` and into `scripts/ci/run-lifecycle-control-gates.sh`.

## Verification

`python3 scripts/verify_vault_read_sop.py` →

```
Vault read SOP check PASSED: 24 required keys covered (16 secret, 8 config);
vault backend INOPERABLE (fail-closed).
```

`python3 -m unittest scripts/tests/test_verify_vault_read_sop.py` → 11 tests, OK. Each
violation class the gate claims to catch is exercised against a real temporary tree, so the
gate is proven to fail, not assumed to.

## Still unavailable

No secret is readable. The inventory and the gate are complete; the vault has no recipient, so
`nixos/secrets/*.enc.yaml` does not exist and every read command fails closed. Recorded as
G-89, status Partial. The prerequisite is an owner action: choose an age or pgp recipient for
`.sops.yaml` and commit the first encrypted file.

This change deliberately does not invent a vault backend or fabricate paths that resolve. A
documented read path that returns nothing is honest; one that pretends to work is the defect
being fixed.

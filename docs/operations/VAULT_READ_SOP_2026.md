# Vault Read SOP — Required Keys (2026)

**Status: INOPERABLE, failing closed.** The inventory is complete and enforced; the vault
behind it is not yet provisioned. Read section 3 before relying on any command here.

Machine-readable source of truth: `platform/vault-keys.json`. Enforced by
`scripts/verify_vault_read_sop.py`.

## 1. The rule

A key the platform marks required — any entry with an empty value in `.env.schema` or
`.env.production.schema` — must never be invented, hardcoded, committed, or remembered by a
person. It is exactly one of:

- **`secret`** — has a documented Vault read path. Read it; never type it.
- **`config`** — explicitly classified as non-secret, with the reason recorded.

If a key is required and is neither, `check:vault-read-sop` fails. There is no third option,
and adding a required key without classifying it breaks CI on purpose.

## 2. What counts as required

Derived automatically from the two schema files, not from this document:

```bash
grep -E '^[A-Z][A-Z0-9_]*=$' .env.schema .env.production.schema
```

The verifier reads the same pattern, so the schema is the only place a key becomes required.

## 3. Prerequisite (the vault is not yet operable)

Commit at least one encrypted nixos/secrets/<env>.enc.yaml; the age recipient is now set in .sops.yaml.

`.sops.yaml` now carries a real age recipient, so a value *could* be decrypted — but no
encrypted file exists yet, so `sops -d` has nothing to open. Every read command in section 4
still fails rather than returning a value. That is the correct behaviour: a missing key must
stop a deployment, not silently produce an empty string.

The age identity sits at `nixos/secrets/conxian-platform.key` (mode 600, gitignored). It is a
long-lived bearer credential on local disk, which is the same weakness as a static cloud key:
lose it and every encrypted file becomes permanently undecryptable, silently, until the first
deploy. `docs/operations/AWS_OIDC_AND_VAULT_MIGRATION_2026.md` describes moving the vault to a
KMS backend so the key stops existing rather than being guarded.

Until the prerequisite is met, the honest status of every secret below is **unavailable**.
Do not work around this by pasting a value into `.env`; that is the defect this SOP exists to
prevent.

## 4. Read procedure

Read one key, on demand, without writing it to disk:

```bash
sops -d --extract '["GATEWAY_JWT_SECRET"]' nixos/secrets/production.enc.yaml
```

Read into a process environment for a single command, never into a shell profile:

```bash
GATEWAY_JWT_SECRET="$(sops -d --extract '["GATEWAY_JWT_SECRET"]' nixos/secrets/production.enc.yaml)" \
  ./scripts/start-service.sh
```

Rules for handling the value:

- Never `echo`, `printf`, or log it. A prefix is still a credential — the gateway's CodeQL
  alerts 116/117 were raised for exactly that.
- Never write it to `.env`, a scratch file, or a chat message.
- Never pass it on a command line that lands in shell history; use the inline-assignment form.
- When a harness needs a key it must mint its own fixture for a process it launches, or read
  the real value via this SOP. It must not carry a literal.

## 5. Secret inventory

All paths are relative to the repository root. `extract` always equals the key name, so the
command in section 4 applies with the key substituted.

| Key | Environments | Read path | Consumer |
|-----|--------------|-----------|----------|
| `GATEWAY_JWT_SECRET` | development, production | `nixos/secrets/production.enc.yaml` | conxian-gateway |
| `GATEWAY_ADMIN_API_KEY` | development, production | `nixos/secrets/production.enc.yaml` | conxian-gateway, admin-dashboard |
| `ADMIN_DASHBOARD_API_KEY` | development, production | `nixos/secrets/production.enc.yaml` | admin-dashboard |
| `CORE_DB_URI` | development, production | `nixos/secrets/production.enc.yaml` | admin-dashboard |
| `SERVICE_KEY_ADMIN_DASHBOARD` | development, production | `nixos/secrets/production.enc.yaml` | admin-dashboard |
| `SERVICE_KEY_GATEWAY` | development, production | `nixos/secrets/production.enc.yaml` | conxian-gateway |
| `SERVICE_KEY_ELIZAOS` | development, production | `nixos/secrets/production.enc.yaml` | elizaos-plugin-conxian |
| `SERVICE_KEY_NEXUS` | development, production | `nixos/secrets/production.enc.yaml` | conxian-nexus |
| `SERVICE_KEY_ORBIT` | development, production | `nixos/secrets/production.enc.yaml` | conxius-orbit (archived) |
| `SERVICE_KEY_WALLET` | development, production | `nixos/secrets/production.enc.yaml` | conxius-wallet |
| `SERVICE_KEY_UI` | development, production | `nixos/secrets/production.enc.yaml` | conxius-platform |
| `SERVICE_KEY_PULSE_BOS` | development, production | `nixos/secrets/production.enc.yaml` | admin-pulse-bos |
| `POSTGRES_PASSWORD` | development, production | `nixos/secrets/production.enc.yaml` | postgres |
| `GRAFANA_PASSWORD` | development, production | `nixos/secrets/production.enc.yaml` | grafana |
| `GCP_SA_KEY_JSON` | development, production | `nixos/secrets/production.enc.yaml` | deployment |
| `GITHUB_RUNNER_TOKEN` | development, production | `nixos/secrets/production.enc.yaml` | ci |

Two of these deserve a note.

`CORE_DB_URI` is a full connection string, so the database password is embedded in it. It is
classified as a secret for that reason — it is not configuration that happens to contain a
secret.

`GCP_SA_KEY_JSON` is a multi-line JSON document. Read it into a file descriptor or a process
environment, never into a shell variable that gets traced.

## 6. Non-secret configuration

These are required but are not credentials. Classifying them honestly keeps the secret list
meaningful; marking everything secret makes the list useless.

| Key | Environments | Why it is not a secret |
|-----|--------------|------------------------|
| `GCP_PROJECT_ID` | development, production | Identifies the target project. |
| `GCP_REGION` | development, production | Deployment placement. |
| `GATEWAY_JWT_ISSUER` | development, production | Public claim value; must match the issuer. |
| `GATEWAY_JWT_AUDIENCE` | development, production | Public claim value; must match the audience. |
| `CONXIAN_BTC_TX_LIFECYCLE_LIMITED_TX_ALLOWLIST` | development, production | Public transaction identifiers. |
| `POSTGRES_USER` | development, production | Role name; the secret is `POSTGRES_PASSWORD`. |
| `GATEWAY_CORS_ORIGIN` | production | Public browser origin. |
| `NEXT_PUBLIC_CORE_API_URL` | production | Compiled into the browser bundle by definition. |

## 7. Values that are not keys

Recorded so nobody "cleans up" a fixture into a vault read, and so a scanner finding here is
answered rather than silenced:

- `acceptance-api-token` — minted by `conxian-gateway:scripts/acceptance/money_path_smoke.py`
  for a gateway that the harness itself launches. Valid only for the duration of the run and
  never against a real deployment.
- `acceptance-settlement-secret` and `acceptance-offline-secret` — same local-harness pattern.

These are the only values permitted to appear as literals, and each is registered in
`platform/vault-keys.json` under `notKeys`.

## 8. Fail-closed behaviour

- Missing secret at startup: the service refuses to start. It does not fall back to a default,
  an empty string, or a development value.
- Vault unreachable: the read fails and the deploy stops. A partial environment is not a
  degraded mode; it is an outage waiting to be misdiagnosed.
- A required key with no SOP entry: CI fails via `check:vault-read-sop` before any deploy.

## 9. Verification

```bash
python3 scripts/verify_vault_read_sop.py
```

It checks that every required key has an entry, that no entry outlives its key, that each
secret names a path inside the vault scope with `extract` equal to the key, that each config
entry states its source and claims no Vault path, that the prose above mentions every key,
and that the inoperable-vault prerequisite is stated verbatim.

## 10. Change process

1. Add or remove the key in the schema file. That is what makes it required.
2. Add or remove the matching entry in `platform/vault-keys.json`.
3. Update the table in this document.
4. Run `python3 scripts/verify_vault_read_sop.py` and `npm run check:vault-read-sop`.

Skipping step 2 or 3 fails CI. That is intentional: an unclassified required key is how
secrets end up hardcoded.

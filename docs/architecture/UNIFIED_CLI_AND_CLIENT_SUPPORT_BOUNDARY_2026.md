# Unified CLI and Client Support Boundary — 2026

> **Status:** active. Delivery lane for
> [#1555](https://github.com/Conxian/conxius-platform/issues/1555) and gaps **G-66 / G-67**.
> Specification: [`CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md`](./CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md).

## What this delivers, and what it does not

#1555 asks for four outcomes. This change delivers three and is explicit about the
fourth:

| # | Requested | State |
| --- | --- | --- |
| 1 | Published signed Gateway + Nexus OCI images, real `nexus` service in compose | **Partial.** `nexus` service added and every placeholder is now reported by a gate. The images themselves do not exist — that is owner-side. |
| 2 | `@conxian/cli` (`conxian-installer`) as the single entry command | **Delivered in source, not published.** `packages/cli` v2026.3.0, six commands. `registry.npmjs.org/@conxian/cli` returned 404 on 2026-12-22, so `npm install -g` does not work yet; run it from a checkout. |
| 3 | Continuous post-install health/recovery path | **Delivered as detection + guidance.** `conxian doctor`, including `--watch`. It does not mutate a remote service. |
| 4 | Documented client support boundary | **Delivered.** §"Client support boundary" below. |

## The command

```bash
npm install -g @conxian/cli
conxian init                 # write conxian.json (mode 0600)
conxian validate             # fail-closed check, no network
conxian generate --target docker-compose \
  --gateway-image ghcr.io/conxian/conxian-gateway:0.2.0 \
  --nexus-image   ghcr.io/conxian/conxian-nexus:0.5.0
conxian preflight            # 8-point connectivity check
conxian doctor               # diagnose + remediation steps
conxian doctor --watch       # poll, report state transitions only
```

| Command | Exit 0 | Exit 1 | Exit 2 |
| --- | --- | --- | --- |
| `init` | config written | config incomplete | usage |
| `validate` | valid | invalid | usage |
| `generate` | artifact written | invalid config | unpinned or unknown image / target |
| `preflight` | all components healthy | any component failing | invalid config |
| `doctor` | all healthy | any failing | invalid config |
| `env` | written or printed | invalid config | usage |

Exit codes are part of the contract, so a CI job can distinguish "the stack is
broken" from "you called the command wrong".

## Design decisions worth knowing

**Images must be pinned.** `generate` refuses an untagged or `:latest` reference.
A generated deployment that silently follows a moving tag is not reproducible, so
the CLI makes the operator name the version rather than guessing one.

**Secrets are references, never literals.** The compose and NixOS renderers emit
`${JWT_SECRET}`, not the value. The Helm renderer emits empty values bound to
`existingSecret`. Only `conxian env` writes real values, and it writes mode `0600`.

**Config is redacted on output.** `init` prints the file it wrote with every secret
truncated to eight characters plus `…redacted`.

**NixOS runs pre-flight before the units start.** A half-built stack never comes up:
`systemd.services.conxian-preflight` is ordered `before` the gateway unit.

**Doctor separates detection from mutation.** Every remediation reports
`automated: false`. The tool tells you what to check; it does not restart a
production service on your behalf.

## Doctor failure classes

| Class | Trigger | First step it suggests |
| --- | --- | --- |
| `nexus-safety-mode` | Nexus detail matches safety-mode/degraded/halted | Check logs, then confirm the Bitcoin RPC is fully synced |
| `ephemeral-cache` | Cache probe fails | Configure append-only persistence and a durable volume |
| `dns-drift` | `ENOTFOUND` / `getaddrinfo` in the detail | Resolve the hostname and check for a stale alias |
| `auth` | Token rejected | Confirm environment and scopes at the Gateway |
| `unreachable` | Connection refused / timeout | Confirm the service listens and no firewall blocks it |
| `misconfigured` | No endpoint or unparseable URI | `conxian validate --config <path>` |

`--watch` reports only state *transitions*, so a long-running poll does not repeat
an unchanged failure every interval.

## Client support boundary

This is the split #1555 §5 requires. Read it before opening a support request.

**The client provides:**

- The PostgreSQL/Neon connection string, and its backups.
- Bitcoin L1 and Stacks L2 RPC endpoints, and their sync state.
- The M2M token, the gateway JWT secret, the optional fiat webhook / Infobip HMAC
  secrets, and the enclave KMS key. There is no gateway admin key: the gateway
  authenticates `/api/v1` and `/admin/v1` with the same bearer `API_TOKEN`.
- Host capacity, DNS for their own domain, and network egress to the above.
- The decision to run a real image rather than a placeholder.

**Conxian provides:**

- The installer and its generators (`@conxian/cli`).
- The fail-closed diagnostic definitions and remediation guidance.
- Published images, **once #1555 item 1 lands** — not before.
- Contract documentation for what a healthy component looks like.

**Neither party may assume:**

- That a green `preflight` means production-qualified. It means the components
  answered at that moment.
- That a placeholder image is a working service. `check:compose-images` names every
  one.
- That `doctor` fixed anything. It never claims to.

## Single source of truth for the installer core

`packages/cli/src/installer.ts` is canonical. The admin dashboard keeps a
**generated** copy because its Dockerfile builds from `services/admin-dashboard`
alone — a workspace dependency on `@conxian/cli` would break the client image build.

```bash
pnpm run sync:installer-core     # regenerate the dashboard copy
pnpm run check:installer-core-sync   # fails when the copy is stale
```

The copy differs from the source only in its header and log shim; `--check` compares
the full rendered text, so any drift fails CI.

## Verification performed

- 25 CLI tests pass (`packages/cli/test/cli.test.ts`).
- 16 dashboard installer tests still pass against the generated copy.
- Real binary exercised end to end: `--version`, `--help`, `init` (0600), `validate`,
  `generate` refusing an unpinned image (exit 2), `generate` with pinned images
  (exit 0), `preflight` failing closed on dead endpoints (exit 1), `doctor` producing
  seven classified remediations.
- Generated compose parsed as YAML: services `db`, `gateway`, `nexus`, `redis`;
  no nginx placeholder; no secret literals.

## Still unavailable

- **The Gateway and Nexus OCI images do not exist.** `generate` will happily pin a
  tag you name; it cannot make that tag real.
- **Signature verification of images** is not implemented anywhere in this repo.
- **`doctor` cannot fix a remote service**, and says so.
- **M2M token validation is a format check.** Scopes are enforced by the Gateway.

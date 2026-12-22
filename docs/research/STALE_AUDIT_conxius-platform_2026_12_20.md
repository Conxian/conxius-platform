# Stale-claim audit — conxius-platform (session 2 of 16)

> **Date:** 2026-12-20 | **Commit:** `359652e` | **Method:** current-facing docs vs code/config
> **Scope:** README, AGENTS, SECURITY, SUPPORT, ARCHITECTURE, RELEASE_POLICY, SESSION,
> `packages/cli/README.md`, `docs/architecture/UNIFIED_CLI_AND_CLIENT_SUPPORT_BOUNDARY_2026.md`
> **Excluded by design:** `docs/audits/*`, `docs/archived-reports/*`, `CHANGELOG.md` history.

## Verdicts

| # | Claim | Source | Evidence | Verdict | Action |
|:--|:---|:---|:---|:---|:---|
| 1 | "Synchronized platform baseline: v0.3.0" | README | `package.json` 0.3.0 | Accurate | — |
| 2 | "conxian-gateway … v0.1.5" | AGENTS lines 23, 577 | Gateway `Cargo.toml` 0.2.0 | **Stale** | Fixed to v0.2.0 |
| 3 | `--gateway-image …:0.1.5` | CLI README, UNIFIED_CLI doc | Gateway 0.2.0 | **Stale** | Fixed to 0.2.0 |
| 4 | "Legacy CircleCI configuration has been intentionally removed" | README | `.circleci/config.yml` present and active | **Stale** | Rewritten: optional lane, GH Actions is source of truth |
| 5 | "Last verified: 2026-11-01" | README (2) | Re-verified 2026-12-20 | Stale date | Updated to 2026-12-20 |
| 6 | Services `admin-dashboard`, `admin-pulse-bos`, `elizaos-plugin-conxian` | README | Directories exist | Accurate | — |
| 7 | `make init/auth/start/bench/deploy` | README | Makefile targets exist | Accurate | — |
| 8 | `system_audit.py`, `hardened_audit.py`, `verify_documentation.py`, `tests.test_validate_local_deployment` | README | Files exist | Accurate | — |
| 9 | Secret Scan / Hygiene / Lifecycle Control / Release workflows | README badges | Workflows exist | Accurate | — |
| 10 | Technical documentation map links | README | All 22 paths exist | Accurate | — |
| 11 | `pnpm lint/typecheck/test` | README | Scripts exist in `package.json` | Accurate | — |
| 12 | `conxian-nexus v0.4.23`, `lib-conxian-core v0.3.3` | AGENTS | Not verified this session | Unverified | Check in their sessions |
| 13 | "amendments are tracked in a new issue" | SESSION.md | Policy instruction; no issue linked | Informational | No change |

## Fixed in this PR

- README: CircleCI statement corrected; "Last verified" → 2026-12-20 (2).
- AGENTS: gateway version → v0.2.0 (2).
- `packages/cli/README.md` and `docs/architecture/UNIFIED_CLI_AND_CLIENT_SUPPORT_BOUNDARY_2026.md`:
  gateway image tag → 0.2.0.

## Unverifiable without runtime

- Managed deployment and provider connectivity acceptance (#466) — needs current receipts.
- Admin dashboard telemetry against a live Gateway — needs a running stack.
- Nexus/core version pins — owned by their repositories.

## Next session

`conxian-nexus` (L1 protocol). Then `conxius-enclave-sdk`, `conxius-wallet`, `conxian_market`,
`lib-conxian-core`, `conxian-business`, the three sites, `.github`, `.github-private`,
`conxian-tenant0-access`, `dual-spiral-research-extension`, `governance-provider`.

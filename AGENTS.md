# Conxian Labs: Agent Instructions (v3.0 — Session 58, Aug 2026)

> **Archive**: `docs/archive/AGENTS_archive_session_58.md` (full historical context)

## Core Directives

1. **OpenSpec First**: All changes must be preceded by an OpenSpec proposal or follow existing change artifacts in `openspec/changes/`.
2. **Authority Coordination**: Active documents contain conflicting Protocol, Nexus, Gateway, and Platform authority claims. Do not choose a side during maintenance work; follow repository ownership boundaries and defer the cross-repository authority decision to issue #1167.
3. **Bitcoin Native**: Always prioritize Bitcoin-anchored height (`burn-block-height`) and Nakamoto readiness (Stacks 4.x; Epoch 4.1 hard fork, SIP-046).
4. **Sovereign Design Alignment**: Adhere strictly to the **Sovereign Earthy** branding (Forest Green `#2E403B`, Nakamoto Gold `#D4A017`). Follow the **Stitch Pattern** for UI/UX reviews as codified in `DESIGN.md`.
5. **Sentinel Security**: Follow zero-trust patterns. Never hardcode secrets. Use `provision-secrets.sh`.
6. **Routing Only**: Conxian is a routing/infrastructure layer — we never touch user data or funds directly. We route payments, settlements, and messages between protocols. We do not hold custody, manage wallets, or execute trades.
7. **Protocol Handoff**: The Conxian protocol/DeFi system creates regulatory risks for Conxian-Labs. Community should own the protocol — conxius-platform manages infrastructure, not the DeFi protocol itself.

## Organization Repository Status

> Canonical source of truth: `.github-private/docs/ECOSYSTEM_REGISTRY.json`. This table is a convenience mirror; on drift the registry wins.

| Repo | Strategic Role | Layer | Status (2026-10-08) |
|------|---------------|-------|----------------------|
| `conxius-wallet` | The Vault | Product | Beta (partial) — native L1 sign+broadcast done; BDK sync-only + 12 non-L1 managers fail-closed (#1283) |
| `conxian-nexus` | The Engine | Infra | Beta (approaching Stable) |
| `conxian-gateway` | The Pipe | Infra | Hosted qualification unverified; use the exact candidate's Gateway startup contract and #466 receipts, not a fixed secret count |
| `conxius-platform` | The UI | Product | Active |
| `lib-conxian-core` | — | SDK | Stable |
| `conxius-enclave-sdk` | — | SDK | Beta / conditional (no value-bearing signing) |
| `conxian_market` | — | Product | Active (`@conxian/market-sdk` published) |

**Layer map**: SDK (`lib-conxian-core`, `conxius-enclave-sdk`) → Infra (`conxian-gateway`, `conxian-nexus`) → Product (`conxius-wallet`, `conxian_market`, `conxius-platform`, `conxian-labs-site`, `conxian.github.io` (archived)) → Governance (`conxian-business`, `.github`, `.github-private`).

**Protocol Handoff status** (Directive #7): infrastructure-only ownership is codified; the community-owned protocol structure, contract transfer, and legal docs remain deferred to #1167 (owner/legal decision — not agent-executable).

## Implementation Patterns

- **Rust (Gateway)**: Use Axum for the HTTP API and `tokio` for background orchestration (per `conxian-gateway`). Maintain modular module boundaries (Mesh, Nexus, Compliance).
- **TypeScript (UI)**: Use the consolidated `coreApi.ts` for all Gateway interactions. Ensure strict type safety and no `any` types.
- **Clarity (Contracts)**: Prioritize mathematical certainty and sBTC integration.
- **Deployment and verification**: Orbit is archived compatibility material and is not an active platform dependency. Current deployment and verification must use versioned platform contracts and an explicitly owned execution surface; until replacement evidence exists, report the capability as unavailable rather than delegating implicitly.
- **Rust toolchain**: 1.100.0 minimum (canonical pin: conxian-business/.github/LTS_VERSIONS.json).

## Session Log

### 2026-12-16 — Org-Wide Acceptance Gate (G-86)
**Trigger**: #1880 merged with two failing checks. Owner directive: "this is the way I need to
check the entire org" and "we don't leave work behind but we prepare."

**What was done**:
- Added `platform/acceptance-matrix.json`: one row per service with its claim, proof command,
  status (`proven` | `failed` | `unproven` | `blocked` | `not-serving`), evidence, `unproven[]`,
  and `tracked_by[]` issue links.
- Added `scripts/acceptance/org_acceptance.py`: prints the truth table, `--run` executes proofs,
  `--check` fails when a service is marked proven without a proof and evidence, or blocked without
  a reason. Wired into `scripts/ci/run-lifecycle-control-gates.sh` as `verify_acceptance_claims`,
  plus `check:acceptance` / `test:acceptance`.
- Proved the gateway money path end to end with `scripts/acceptance/money_path_smoke.py`
  (conxian-gateway PR #1524): real binary + real Postgres + stubbed Paystack.
- Ran every provable service's proof: nexus (~430 tests), lib-conxian-core, market (552),
  platform-ui (467), tenant0-access (8/8), org-policy (9/9 contexts, no bypass).

**Current truth: 8/14 proven, 0 unproven, 2 not-serving, 4 blocked.**

**Key discoveries**:
- The two checks that failed on #1880 — `All required checks complete` and `Enforce branch
  promotion rules` — are now in `main-required-checks` with `bypass=0`. The original ask is closed.
- `conxian-nexus` `cargo test` exits 101 on a clean checkout: ten conformance tests require an
  exact disposable fixture (role `conformance`, database `conformance_test`,
  `ALLOW_DESTRUCTIVE_TEST_RESET=true` as the literal string, no inherited `PG*`). With the fixture,
  all pass. #439's evidence was blocked by fixture knowledge, not missing code. Tracked by nexus#913.
- `internal/engine/src/stacks/contract_bridge.rs` claims it signs and broadcasts Clarity calls. It
  does neither: no serialization, no secp256k1 signing, no `/v2/transactions` anywhere in the repo.
  Tracked by gateway#1526; the real capability is #975, still `state:blocked` on a testnet vault.
- Card checkout is complete and works with no merchant account and no money moved, but is gated
  behind `PAYSTACK_CHECKOUT_ENABLED` (default false) until the settlement gate (Business #2299) is
  qualified. Whether that gate means fiat payout or on-chain fee distribution decides whether #975
  is on the critical path to first revenue. Tracked by business#2772.
- `conxian-tenant0-access` has CircleCI disabled ("drop-all-build-requests"), so its 8-check guard
  only runs locally. Tracked by tenant0-access#80.

**Files touched**: `platform/acceptance-matrix.json`, `scripts/acceptance/org_acceptance.py`,
`scripts/ci/run-lifecycle-control-gates.sh`, `package.json`, `AGENTS.md`

**Gaps identified / filed**: conxian-gateway#1526, #1527, #1528; conxian-nexus#913;
conxian-tenant0-access#80, #81, #82; conxius-platform#1888, #1889; conxian-business#2772.

**Gotchas**:
- Root `npm install --no-save --no-package-lock --engine-strict=false` does not install vitest; the
  dashboard suite must be installed and run inside `services/admin-dashboard`.
- The gateway binds `PORT` and its health route is `/api/v1/health`, not `/health`.
- The gateway fails closed on boot without `SETTLEMENT_INGRESS_SECRET`, `OFFLINE_QUEUE_SECRET` and
  `API_TOKEN`, and rejects a `callback_url` outside `PAYSTACK_ALLOWED_CALLBACK_ORIGINS`.
- `/billing/metered/{tenant_id}` is a GET and is operator-gated; a customer key correctly gets 401.
- `verify/ci.sh` in tenant0-access needs an unshallowed clone for the backup/restore drill.

### 2026-12-16 — Promotion Merge Gate Integrity (G-87, G-88, #1880)
**Trigger**: #1880 merged into `main` with two required checks not green.

**What was done**:
- Diagnosed two independent defects. The failing check was real: the promotion
  body generator dropped the `Required approvers (CODEOWNERS)` line that
  `branch_promotion_policy.py` began requiring in `8735d47`; the `a1431d5`
  rewrite replaced the template section and nothing bound generator to gate.
  The merge itself was possible because the `main` ruleset carried
  `required_status_checks` **and** `pull_request` under one
  `OrganizationAdmin`/`bypass_mode: pull_request` bypass actor, so the
  Auto-Promotion `gh pr merge --admin` loop skipped the checks too.
- Extracted the body into `scripts/promotion_pr_body.py` and added
  `scripts/tests/test_promotion_pr_body_gate.py`, which runs the rendered body
  through the real policy. Generator/gate drift now fails CI.
- Added `scripts/promotion_merge_gate.py`; the workflow waits for `ready`
  before calling the merge endpoint and aborts on any failed or unfinished run.
  `cancelled`/`stale` count as failures.
- Split the live rulesets: `main-required-checks` (9 contexts, `deletion`,
  `non_fast_forward`, no bypass) and `main` (review rule only, owner bypass
  retained), both covering `main` and `staged`. Required checks can no longer
  be bypassed by any token.
- Declared the contract in `platform/branch-protection/rulesets.json`, enforced
  by `scripts/verify_branch_protection.py` in the new `Branch Protection
  Contract` workflow. The invariant: a ruleset carrying required status checks
  must not carry a bypass actor.
- The automation now attests real code-owner approvals into the pack instead of
  leaving `MISSING` when a review exists.

**Key discoveries**:
- A ruleset bypass applies to the whole ruleset. "Admin bypasses review only" is
  not a thing; the only way to make checks mandatory is to put them in a ruleset
  with no bypass actor.
- The `main` ruleset also covers `refs/heads/staged`, so the same bypass was
  silently letting dev->staged promotions skip checks and review.
- `PERSONAL_ACCESS_TOKEN`/`GITHUB_PAT` can write rulesets; the default
  `GITHUB_TOKEN` reads them but returns 403 on write ("Resource not accessible
  by integration"). The same token cannot list Actions secrets.

**Gaps identified**:
- The review rule remains owner-bypassable, so automation can still promote
  without a human approval. That is #1687's open owner decision, recorded as
  `MISSING` in every pack.

**Files touched**: `scripts/promotion_pr_body.py`, `scripts/promotion_merge_gate.py`,
`scripts/verify_branch_protection.py`,
`scripts/tests/test_promotion_pr_body_gate.py`,
`scripts/tests/test_promotion_merge_gate.py`,
`scripts/tests/test_verify_branch_protection.py`,
`.github/workflows/auto-promotion.yml`,
`.github/workflows/branch-protection-verify.yml`,
`.github/workflows/promotion-policy-tests.yml`, `platform/branch-protection/rulesets.json`,
`.github/CODEOWNERS`, `docs/agents/PROMOTION_RUNBOOK.md`, `docs/GAPS.md`, `package.json`,
`openspec/changes/2026-12-16-promotion-merge-gate-integrity/`, `AGENTS.md`

### 2026-11-30 — DAO Governance Provider Boundary (G-83, G-84)
**Trigger**: Which DAO system should a client run, and does the platform modularise or
connect to all?

**What was done**:
- Added `governance` to the provider class enum
  (`platform/provider-capability-manifest.schema.json`, `PROVIDER_IDS` in
  `scripts/verify_provider_capabilities.py`) and a `governance` taxonomy entry with an
  empty accepted list, so every governance manifest fails closed.
- Declared nine governance capabilities in `schemas/capabilities.json` (7 `known`,
  2 `unavailable`); added `governance` to `OWNER_NAMESPACE` so ids resolve as
  `governance.<id>`; added `registryStatus.governanceBoundary`. `productionSupportedCount`
  stays 0.
- Added `platform/neutral-governance-action.schema.json` (closed object; `anchor` and
  `signature` required when `binding` is true; `weightSource` required) plus
  `scripts/neutral-governance-action.ts` for replay/expiry/binding rejection. 13 tests.
- Removed the hardcoded `conxian-sbtc-yield-policy` poll from `defaults.ts`; `/frames/vote`
  is now provider-gated (`CONXIAN_GOVERNANCE_PROVIDER`, `CONXIAN_GOVERNANCE_PROPOSAL_ID`),
  renders `unavailable` with a reason, records nothing when unbound, and labels the tally
  a non-binding signal. 3 tests.
- Wrote `docs/architecture/DAO_INTEGRATION_AND_SOVEREIGN_GOVERNANCE_2026.md` (vendor
  assessment, five-layer model, modularise-vs-connect-to-all decision, sequencing) and
  registered G-83/G-84 in `docs/GAPS.md`.

**Key discoveries**:
- The platform could not accept a governance manifest at all: `provider.id` was an enum
  of four values and the runtime verifier hardcoded the same set in a second place. Both
  had to change, or the schema and the gate would disagree.
- `verify_capabilities_catalog.py` requires `firstWaveCapabilitySet` to equal the declared
  id set *exactly*, so adding a capability is never a one-line edit.
- `verify_service_catalog.py` maps `owner` to a namespace through a hardcoded
  `OWNER_NAMESPACE`; a new owner value fails the catalog gate even though the registry
  gate passes.
- Ajv `strict: true` rejects `required` inside `if/then` when the property is only defined
  in the parent, and rejects `maxItems` without a local `type: "array"`. Both surfaced as
  schema-compile errors, not validation errors.
- The KB validator checks dangling relationship *targets* only, never dangling *keys*, so
  a stale empty key passes CI. Pruned the one that existed and linked the two new entries.

**Files touched**: `platform/provider-capability-manifest.schema.json`,
`platform/provider-taxonomy.lock.json`, `platform/neutral-governance-action.schema.json`,
`schemas/capabilities.json`, `scripts/verify_provider_capabilities.py`,
`scripts/verify_service_catalog.py`, `scripts/neutral-governance-action.ts`,
`scripts/validate_neutral_governance_action.test.ts`,
`scripts/validate_provider_capabilities.test.ts`,
`tests/fixtures/provider-capabilities/{taxonomy.fixture.json,rejected-governance-taxonomy-drift.manifest.json}`,
`services/admin-dashboard/src/lib/sidl/defaults.ts`,
`services/admin-dashboard/src/app/frames/vote/route.ts`,
`services/admin-dashboard/src/app/frames/vote/image/route.tsx`,
`services/admin-dashboard/src/tests/governanceFrame.test.ts`,
`docs/architecture/DAO_INTEGRATION_AND_SOVEREIGN_GOVERNANCE_2026.md`, `docs/GAPS.md`,
`docs/README.md`, `.knowledge-store.json`, `package.json`,
`openspec/changes/2026-11-30-dao-governance-provider-boundary/`, `AGENTS.md`

**Gaps identified**:
- No governance provider taxonomy version is pinned, so no governance manifest is
  accepted. That is the correct fail-closed state and must not be "fixed" by inventing a
  version.
- Actor signature verification is presence-and-shape only (same gap as G-73/G-77).
- No live observe adapter exists against a real Snapshot space or Clarity contract.

**Gotchas**:
- `pnpm` is unavailable in this sandbox and `.npmrc` sets `engine-strict=true` against
  Node 26, so verification used `npm install --no-save --no-package-lock
  --engine-strict=false` plus `./node_modules/.bin/{tsx,vitest,tsc}`.
- The frame state attribute is HTML-escaped, so assertions must match `&quot;`, not `"`.
- `renderFarcasterFrameHtml` renders buttons only; there is no text body, so an
  `unavailable` state must be expressed through the image URL and button set.

**Community and funding alignment (same session, follow-up)**:
- Opened #1707 (umbrella: what shipped, what is still unavailable, acceptance),
  #1708 (Snapshot observe adapter), #1709 (Clarity observe adapter),
  #1710 (signature verification — highest-value gap), #1711 (manifest example and
  conformance proof, `good first issue`), #1712 (owner decisions: taxonomy version,
  anchoring policy, community DAO ownership — not code-completable, not bountiable).
- Posted an alignment record on #1167 so the protocol-handoff issue stays accurate: the
  platform declares a governance provider class and claims no protocol or community
  authority.
- Added `docs/community/GOVERNANCE_CHALLENGES.md` (contribution ladder, acceptance rules,
  funding status) and `docs/architecture/COMMUNITY_FUNDING_AND_DEV_CYCLES_2026.md`
  (funding landscape, dev cycles against registered issues, model comparison). Registered
  G-85.
- No bounty labels were applied: `BOUNTY_PAYOUT_ACTIVE=false` and
  `docs/BOUNTY_POLICY.md` rule 2 forbid opening a funded bounty before the rail and the
  gates exist. Challenges are `help wanted`, and every issue says so explicitly.

**Funding findings worth keeping**:
- The repository already has both halves of a community-funded cycle: the CU ledger
  (`openspec/specs/contributor-claim-ledger-policy.spec.md` — 12/8/6/4/3 base CU, 40 CU
  monthly cap, append-only, revocation paths) and the four activation gates
  (`evaluateActivationGates()`, surfaced read-only at
  `/api/v1/governance/claims/activation-status`). What is missing is the pool, and
  `PLATFORM_ECONOMY_POLICY_2026.md` forbids the platform from being it.
- Verified by GitHub API: `ethereum-optimism/Retro-Funding` pushed 2026-02-11 (season data
  and algorithms published), `drips-network/app` 2026-11-23 and `drips-network/rpgf` (round
  service, SIWE/EVM), `golemfoundation/octant` 2026-08-17, while `allo-protocol/allo-v2`
  (2025-04-08) and `jbx-protocol/juice-contracts-v3` (2024-02-19) are dormant. Recommendation:
  retroactive funding over merged work now, upfront bounties only after the gates, streaming
  for retainers.
- Tavily was over quota this session; verification fell back to the GitHub API, which is a
  better primary source for "is this project alive" anyway.

### 2026-11-30 — Unified CLI Installer (G-79..G-82, #1555)
**Trigger**: #1555 requires a client to self-host a Conxian stack with one command.

**What was done**:
- Added `packages/cli` (`@conxian/cli`) with `bin` entries `conxian` and
  `conxian-installer`. Commands: `init`, `validate`, `env`, `generate`, `preflight`,
  `doctor`. Exit codes are contractual: 0 success, 1 check failed, 2 usage.
- Renderers for docker-compose, NixOS, Helm, systemd. All refuse untagged/`:latest`
  images and emit secret references, never literals. NixOS orders pre-flight before the
  gateway unit.
- `doctor` classifies failures (`nexus-safety-mode`, `ephemeral-cache`, `dns-drift`,
  `auth`, `unreachable`, `misconfigured`) and reports `automated: false` for all.
  `--watch` reports state transitions only.
- Added the missing `nexus` service to `docker-compose.yml`; added
  `scripts/verify_compose_images.py` to the lifecycle gates so all five placeholders are
  named in CI output.
- Made `packages/cli/src/installer.ts` canonical; the dashboard copy is generated by
  `scripts/sync-installer-core.mjs`, gated by `check:installer-core-sync`.
- 25 CLI tests; 16 dashboard installer tests still pass.

**Key discoveries**:
- The installer logic already existed and was good (real TCP/JSON-RPC probes, honest
  about format-only token checks) — it was just unreachable outside the dashboard.
  The gap was packaging, not capability.
- The dashboard Dockerfile copies **only** `services/admin-dashboard` into the builder
  stage, so a workspace dependency on `@conxian/cli` would break the client image
  build. Hence the generated-copy approach rather than a package dependency.
- ESM output needs explicit `.js` extensions in relative imports even though
  `moduleResolution: Bundler` typechecks without them. The build passed and the binary
  failed at runtime until the specifiers were fixed.

**Files touched**: `packages/cli/**` (package.json, tsconfig, vitest.config, README,
src/{installer,config,generators,doctor,cli,index}.ts, test/cli.test.ts),
`scripts/sync-installer-core.mjs`, `scripts/verify_compose_images.py`,
`services/admin-dashboard/src/lib/support/installer.ts` (now generated),
`services/admin-dashboard/Dockerfile`, `docker-compose.yml`, `.env.example`,
`pnpm-workspace.yaml`, `package.json`, `scripts/ci/run-lifecycle-control-gates.sh`,
`docs/architecture/UNIFIED_CLI_AND_CLIENT_SUPPORT_BOUNDARY_2026.md`,
`openspec/changes/2026-11-30-unified-cli-installer/`, `docs/GAPS.md`, `docs/README.md`,
`AGENTS.md`

**Gaps identified**:
- The signed Gateway and Nexus OCI images still do not exist; `generate` pins a tag the
  client names but cannot make it real. #1555 item 1 remains owner-side.
- `doctor` detects and advises; it never mutates a remote service.

**Gotchas**:
- Adding a workspace member requires adding its `package.json` to the admin-dashboard
  Dockerfile `COPY` list, or `pnpm install --frozen-lockfile` in the image breaks.
- A zero-dependency workspace member gets no `pnpm-lock.yaml` importer entry; that is
  fine and the filtered frozen install still passes.
- Root has no `@types/node`; follow the repo convention and pass
  `--typeRoots services/elizaos-plugin-conxian/node_modules/@types --types node`.
- `npx vitest` inside a package without a vitest dependency tries to install it and
  hangs on the prompt. Run `./node_modules/.bin/vitest` after adding the devDependency.


### 2026-11-30 — Capability Lifecycle Display (G-77, G-78)
**Trigger**: #1426 and #1450 require the control plane to display `known` vs `configured`
vs `healthy` vs `production-supported` separately.

**What was done**:
- Added `lib/capability-disposition.ts`: resolves a claim to exactly one lifecycle state,
  records a named reason for every downgrade. `production-supported` needs all five
  evidence dimensions, a reference, and a fresh timestamp. Repeated rows for one
  capability collapse into one disposition and a duplicate can never upgrade a claim.
- Added `lib/capability-registry.ts`: maps `schemas/capabilities.json` to claims and
  fails closed when the registry cannot be read (reports unavailable, never empty).
- Added `/capabilities` route rendering the states separately, plus the nav entry.
- Declared `bitcoinRooted` per registry disposition and `registryStatus.scope`;
  `verify_capabilities_catalog.py` now enforces the boundary.
- Added `capabilityRelationships` (capabilities + upgrade/rollback gates) to every local
  service; `verify_service_catalog.py` requires it and fails on unresolvable references.
- 38 new tests (26 disposition, 12 registry); 544 total pass.

**Key discoveries**:
- The platform had **no** representation of the four states. `live-provider-status.ts`
  reports liveness, which is a connectivity fact, not a capability fact, and no page
  read `schemas/capabilities.json` at all.
- Rendered state: 16 capabilities, **0 production-supported**, 14 Bitcoin-rooted,
  2 universal-chain; Known 5, Unavailable 2, Historical 9. Zero production support is
  correct while no provider taxonomy version is pinned.
- `docs/architecture/ORBIT_CLI_CONTRACT.md` already carried a #1450 reconciliation
  banner (2026-11-12); it is not a live drift.

**Files touched**: `services/admin-dashboard/src/lib/capability-disposition.ts`,
`services/admin-dashboard/src/lib/capability-registry.ts`,
`services/admin-dashboard/src/app/capabilities/page.tsx`,
`services/admin-dashboard/src/app/layout.tsx`,
`services/admin-dashboard/src/tests/capabilityDisposition.test.ts`,
`services/admin-dashboard/src/tests/capabilityRegistry.test.ts`,
`schemas/capabilities.json`, `platform/services.catalog.json`,
`scripts/verify_capabilities_catalog.py`, `scripts/verify_service_catalog.py`,
`docs/architecture/CAPABILITY_LIFECYCLE_DISPLAY_2026.md`,
`openspec/changes/2026-11-30-capability-lifecycle-display/`, `docs/GAPS.md`,
`docs/README.md`, `AGENTS.md`

**Gaps identified**:
- Signature authentication, evidence-reference verification, and a pinned provider
  taxonomy remain owner-side prerequisites.

**Gotchas**:
- A `capabilityRelationships` reference must use the UI namespace form
  (`platform.monitor-control`), not a bare registry id; the verifier rejects bare ids.
- The admin-dashboard `start` script binds to `$HOSTNAME`, not loopback, so curl
  `http://127.0.0.1:PORT` fails with exit 7. Use `http://$(hostname):PORT`.


### 2026-11-29 — Capability Contract, Knowledge-Base Integrity & Organization Alignment
**Trigger**: User asked to work through issues, the knowledge base, organization-wide alignment, and platform capability upgrades.

**What was done**:
- Added the provider capability manifest contract (JSON Schema 2020-12, taxonomy lock, fail-closed validator, 22 tests with 10 rejection fixtures) and wired it into the lifecycle gate. Resolves the schema/validator/gate criteria of #1426 and #1450.
- Reconciled `schemas/capabilities.json` from a "Platform–Orbit Capability Registry" into the Conxian Capability Registry with per-record dispositions: 9 historical, 2 unavailable, 5 known, 0 production-supported. Added `check:capabilities-catalog`.
- Fixed organization model drift: removed `Conxian/Conxian` and `Conxian/conxian_ui` (both HTTP 404), marked `conxian.github.io` archived, added `conxian-tenant0-access` and `conxian-org-site`, and extended `verify_repository_references.py` to reconcile `organizationRepositories`.
- Repaired the self-evolving knowledge base: structural validation with quarantine, supersession-based compaction, real route-file auth detection replacing `const hasAuthPattern = true`, honest test-file-ratio reporting replacing a fabricated coverage figure, and section resolution against this document. Added `check:knowledge-store`.
- Audited all 14 organization repositories and recorded the findings in `docs/audits/2026-11-29-organization-alignment-audit.md`.

**Key discoveries**:
- The knowledge store's `avgConfidence` was `null` because one malformed entry (`type`/`confidenceScore` instead of `category`/`confidence`) made the sum `NaN`, which serialises to `null` and reads as "no data" rather than "corrupt data".
- Repeated detection runs appended instead of superseding, so 20 stale duplicates asserted the same claims with different numbers. The store went from 28 entries to 7.
- The pattern detector never inspected a route file; `hasAuthPattern` was hardcoded `true`. Real measurement: 29 of 43 route handlers call `validateAdminAuth`.
- The reported "22.2% coverage" was a test-file/TS-file ratio. Actual ratio is 26.6% (58/218). No coverage instrumentation exists, so coverage must not be claimed.
- Two repositories in the organization catalog do not exist, one archived repository was listed active, and two live repositories were missing. The verifier only checked `services[]`, so none of it could fail CI.
- No repository consumes the 40 reusable workflows hosted in `conxian-business`; org CI is copy-pasted (`branch-promotion-policy.yml` in 10 repos).
- Dependabot and secret-scanning state is **unknown, not clean**, for all 14 repositories: the token returns HTTP 403 for both APIs.

**Files touched**: `platform/provider-capability-manifest.schema.json`, `platform/provider-taxonomy.lock.json`, `platform/provider-manifests/README.md`, `platform/services.catalog.json`, `platform/repository-references.json`, `schemas/capabilities.json`, `scripts/verify_provider_capabilities.py`, `scripts/verify_capabilities_catalog.py`, `scripts/verify_repository_references.py`, `scripts/verify_platform_economy.py`, `scripts/validate_provider_capabilities.test.ts`, `scripts/kb/knowledge-store.ts`, `scripts/kb/knowledge-store.test.ts`, `scripts/kb/detect-patterns.ts`, `scripts/kb/generate-updates.ts`, `scripts/kb/validate_store.py`, `scripts/kb/compact-store.ts`, `scripts/ci/run-lifecycle-control-gates.sh`, `tests/fixtures/provider-capabilities/`, `docs/architecture/PROVIDER_CAPABILITY_MANIFEST_CONTRACT_2026.md`, `docs/audits/2026-11-29-organization-alignment-audit.md`, `openspec/changes/2026-11-29-platform-capability-and-kb-integrity/proposal.md`, `docs/GAPS.md`, `docs/README.md`, `package.json`, `AGENTS.md`

**Gaps identified**:
- Signature authentication and evidence verification are not implemented; the validator checks presence and shape only. Both are provider-owned.
- No provider taxonomy version is pinned, so no manifest is accepted. This is the correct fail-closed state and must not be "fixed" by inventing a version.
- Twelve organization-wide actions require owner permissions; all are listed in the alignment audit.
- Docker/Compose runtime verification still requires a Docker-enabled runner.

**Gotchas**:
- `Object.values()` on a `Map` returns `[]`. Use `Array.from(map.values())`. This silently emptied the knowledge store on the first compaction attempt.
- The platform economy scanner is a substring scan over `platform/**`. Contracts that *prohibit* a term (for example `"custody": {"const": false}`) must be allowlisted with justification; test fixtures belong under `tests/` because that path is ignored.
- `engine-strict=true` and `.nvmrc` pin Node 26. Node 24 fails `pnpm install`.

### 2026-08-26 — Repository and Service Readiness Audit
**Trigger**: User requested a full repository, services, workflow, and functionality review with remediation.

**What was done**:
- Audited repository discovery, open issues/PRs, service manifests, service entrypoints, workflows, Compose configuration, and gap markers.
- Added OpenSpec proposal `openspec/changes/2026-08-26-service-readiness-audit/proposal.md`.
- Corrected default nginx placeholder health probes and removed a false no-op lint success script.
- Declared the Next.js dashboard package as ESM to remove its module-mode build warning.
- Verified frozen install, dependency consistency, tests, typechecks, and builds.

**Key discoveries**:
- Three executable workspace services/packages are present: admin-dashboard, admin-pulse-bos, and elizaos-plugin-conxian.
- Docker is unavailable in the sandbox, so Compose startup could not be executed locally.
- Gateway and UI Compose images are intentionally external dependency slots; defaults remain nginx placeholders.
- The admin-dashboard build still reports a non-fatal NFT tracing warning caused by required filesystem-backed M2M registry logic.

**Files touched**: `docker-compose.yml`, `services/admin-dashboard/package.json`, `services/admin-pulse-bos/package.json`, `openspec/changes/2026-08-26-service-readiness-audit/proposal.md`, `AGENTS.md`

**Gaps identified**:
- Docker/Compose runtime verification requires a Docker-enabled runner.
- External Gateway/UI images and protocol services are outside this repository boundary.

**Gotchas**:
- Docker/Compose runtime verification requires a Docker-enabled runner.
- External Gateway/UI images and protocol services are outside this repository boundary.

### 2026-08-26 — Organization PaaS Alignment
**Trigger**: User approved alignment of the organization repositories around a platform-as-a-service outcome.

**What was done**:
- Added OpenSpec proposal `openspec/changes/2026-08-26-organization-paas-alignment/proposal.md`.
- Added `docs/architecture/ORGANIZATION_PAAS_BLUEPRINT_2026.md` defining repository roles, contract spine, golden path, and phased delivery.
- Linked the blueprint from `docs/README.md`.

**Key discoveries**:
- `conxius-platform` already owns deployment orchestration, lifecycle gates, verification, and telemetry by the boundary contract.
- The organization has distinct strategy, data-plane, proof, protocol, security, deployment, product, and experience repositories; the PaaS must coordinate them without absorbing their authorities.
- Git/CI/GitOps-first desired state is safer than direct portal-to-cloud mutation.

**Files touched**: `openspec/changes/2026-08-26-organization-paas-alignment/proposal.md`, `docs/architecture/ORGANIZATION_PAAS_BLUEPRINT_2026.md`, `docs/README.md`, `AGENTS.md`

**Gaps identified**:
- Manifest and verification contracts need broader machine-readable fixtures and cross-repository compatibility checks.
- Cross-repository workflow reuse and service catalog ingestion require coordinated external-repository PRs.
- Docker/runtime and live external-service validation remain environment-dependent.

**Gotchas**:
- Backstage, Argo CD, and Crossplane are reference patterns, not immediate authorities; contract and evidence foundations come first.

### 2026-08-26 — Organization Lifecycle Audit
**Trigger**: User approved a full organization repository, service, issue, PR, and project alignment review.

**What was done**:
- Added machine-readable local service catalog `platform/services.catalog.json`.
- Added `scripts/verify_service_catalog.py` and wired it into the lifecycle gate and reusable CI workflow.
- Added `docs/audits/2026-08-26-organization-lifecycle-audit.md` and linked it from `docs/README.md`.

**Key discoveries**:
- Local services are `admin-dashboard` (active), `admin-pulse-bos` (source-consumed), and `elizaos-plugin-conxian` (active).
- `conxius-orbit` is archived upstream and must be treated as a compatibility dependency until ownership confirms replacement.
- No local service is safe to delete yet under the required evidence policy; low activity alone is insufficient.
- GitHub Projects could not be enumerated with the current token because `projectsV2` access is unavailable.

**Gaps identified**:
- Cross-repository manifest/verification fixtures and compatibility matrices remain to be coordinated with owning repositories.
- Docker/Compose runtime validation requires a Docker-enabled runner.

### 2026-08-26 — Live Data and Retirement Remediation
**Trigger**: User approved removal of synthetic production surfaces and alignment to a neutral PaaS control plane.

**What was done**:
- Added OpenSpec proposal `openspec/changes/2026-08-26-live-data-remediation/proposal.md`.
- Replaced hardcoded multidimensional metrics with a no-store Gateway `/api/v1/metrics` adapter.
- Added explicit live/unavailable source and observation metadata.
- Removed the rendered usage simulator, FDC3 panel, and BOS stub from the multidimensional dashboard.
- Added `docs/audits/2026-08-26-live-data-retirement-register.md` with non-destructive organization retirement actions.

**Key discoveries**:
- The configured Gateway endpoint is not available to the local dashboard runtime, so the metrics route correctly returns HTTP 503 rather than fabricated values.
- Test-only mocks remain in tests; remaining production simulation/deprecation markers require separate owner-approved migrations.
- External repository deletion/archive was not performed; retirement actions are documented for owner coordination.

**Gaps identified**:
- Gateway `/api/v1/metrics` contract must be confirmed by the Gateway owner.
- Organization-wide live adapters require each source repository's supported read contract and credentials.
- GitHub Projects access and Docker/Compose runtime verification remain environment-dependent.

### 2026-08-26 — Cross-Repository Platform Readiness Audit
**Trigger**: User approved inspection of all organization repositories and platform setup.

**What was done**:
- Inspected all 14 visible Conxian organization repositories, including archived `conxius-orbit` and organization metadata repositories.
- Verified repository-local discovery, service catalog, security, dependency consistency, and full test gates.
- Added `docs/audits/2026-08-26-platform-readiness-audit.md` with repository matrix, evidence, boundaries, and owner-coordinated actions.
- Linked the audit from `docs/README.md` without modifying remote repositories or GitHub settings.

**Key discoveries**:
- Platform-local controls pass; organization-wide readiness cannot be claimed without owner evidence from external repositories.
- No inspected `main` branch returned available branch-protection data through the read-only token.
- Archived Orbit remains a compatibility dependency pending an explicit replacement decision.

**Files touched**: `docs/audits/2026-08-26-platform-readiness-audit.md`, `docs/README.md`, `AGENTS.md`

**Gaps identified**:
- Organization rulesets/branch protection, cross-repository manifests, reusable workflow adoption, live deployment evidence, Docker runtime evidence, and GitHub Projects access require external coordination.

### 2026-08-26 — Full Connection Audit Follow-up
**Trigger**: User-approved audit of databases, app integrations, knowledge bases, agents, and docs.

**What was done**:
- Re-ran repository discovery, governance checks, hardened security audit, dependency consistency, and test suite.
- Probed configured Supabase and Upstash endpoints without exposing credentials or response bodies.
- Added a compatibility alias for `check:dependencies` and recorded sanitized findings in `docs/audits/2026-08-26-connection-audit.md`.

**Key discoveries**:
- Supabase is network-reachable; its API root returns expected HTTP 404.
- Upstash is network-reachable and correctly requires authentication with HTTP 401 for an unauthenticated probe.
- Gateway, Oracle, Stacks, Tableland, and Kwil live probes are blocked by missing endpoint configuration in the shell environment.
- Docker is unavailable, so Compose startup and container health remain deferred.

**Files touched**: `package.json`, `docs/audits/2026-08-26-connection-audit.md`, `AGENTS.md`

**Gaps identified**:
- Live schema/permission checks and migrations require MCP access and explicit per-target migration records.
- Compose verification requires a Docker-enabled runner.

**Gotchas**:
- The repository's canonical dependency script is `check:dependency-consistency`; the compatibility alias now points to it.

### 2026-08-26 — Platform Gap Remediation
**Trigger**: User approved investigation and remediation of all gaps found in the conversation and readiness audit.

**What was done**:
- Added OpenSpec proposal `openspec/changes/2026-08-26-platform-gap-remediation/proposal.md`.
- Added `scripts/verify_org_readiness.py` and package commands for repeatable cross-repository evidence collection.
- Added readiness tests and fail-closed handling when GitHub authentication is unavailable.
- Corrected CI documentation so local workflow files are not presented as proof of remote branch protection.
- Documented database URL precedence and component-variable fallback in the connection audit.
- Updated the active gap register and platform audit with current evidence interpretation.

**Key discoveries**:
- Local platform checks pass; the GitHub CLI in the execution shell was not authenticated, so organization readiness collection correctly failed closed.
- Remote branch protection, deployment health, Docker runtime, cross-repository manifests, and external ownership decisions remain outside this repository's mutation boundary.

**Files touched**: `openspec/changes/2026-08-26-platform-gap-remediation/proposal.md`, `scripts/verify_org_readiness.py`, `scripts/verify_org_readiness.test.ts`, `package.json`, `docs/GAPS.md`, `docs/CI_CD_BASELINE_GAP_ANALYSIS.md`, `docs/audits/2026-08-26-connection-audit.md`, `docs/audits/2026-08-26-platform-readiness-audit.md`, `AGENTS.md`

**Gaps identified**:
- Organization-wide verification requires an authenticated GitHub CLI or owner-provided evidence.
- Docker/live service checks and external repository changes require separate environments and owner coordination.

### 2026-08-26 — Page and Organization Surface Audit
**Trigger**: User requested an audit of all pages against the conversation and all organization repositories.

**What was done**:
- Audited all 15 dashboard page routes in the local preview; every route returned HTTP 200.
- Browser-verified overview, unavailable metrics, settings, launch, and shared navigation surfaces.
- Added `docs/audits/2026-08-26-page-and-organization-surface-audit.md` and linked it from `docs/README.md`.

**Key discoveries**:
- The dashboard is fail-closed for unavailable live metrics and contributor profile data, but the error states need more actionable operator context.
- Shared navigation is crowded and not responsive at the audited desktop width; settings lacks visible save-state/confirmation evidence.
- Several page heading trees and active-navigation semantics need an accessibility pass.
- Organization-wide GitHub controls and runtime evidence remain externally constrained.

**Files touched**: `docs/audits/2026-08-26-page-and-organization-surface-audit.md`, `docs/README.md`, `AGENTS.md`

**Gaps identified**:
- Responsive shared layout and design-token cleanup.
- Settings interaction status and high-privilege workflow review.
- Actionable live-source error metadata without exposing secrets.
- Full keyboard, focus, heading, and active-navigation verification.

### 2026-08-26 — Orbit Retirement and Gateway Decentralization Review
**Trigger**: User approved removal review for Orbit and expansion of Gateway decentralization.

**What was done**:
- Added OpenSpec proposal `openspec/changes/2026-08-26-orbit-retirement/proposal.md`.
- Marked archived Orbit as historical/non-active in the service catalog and added `platform/repository-references.json`.
- Added `check:repository-references` to reject archived repositories as active service owners/dependencies.
- Added `docs/architecture/GATEWAY_DECENTRALIZATION_CONTRACT_2026.md` covering provider plurality, evidence-based routing, bounded coordination, fail-closed behavior, and no custody.
- Added `docs/audits/2026-08-26-orbit-and-gateway-migration-review.md` with current-code findings and migration advice.
- Updated current agent guidance and knowledge graph to stop treating Orbit as active.

**Key discoveries**:
- Orbit should not be deleted or blanket-purged from historical evidence; it is archived compatibility material.
- Gateway has the strongest current replacement surface, but must remain a decentralized routing/data plane rather than a single authority.
- Valid `Conxian/...` links need classification, not blanket removal.

**Files touched**: `openspec/changes/2026-08-26-orbit-retirement/proposal.md`, `platform/services.catalog.json`, `platform/repository-references.json`, `scripts/verify_repository_references.py`, `package.json`, `docs/architecture/GATEWAY_DECENTRALIZATION_CONTRACT_2026.md`, `docs/audits/2026-08-26-orbit-and-gateway-migration-review.md`, `docs/README.md`, `AGENTS.md`

**Gaps identified**:
- Gateway owners still need to publish provider capability and verification fixtures.
- Remote repository deletion/archive decisions and GitHub policy changes require owner permissions.
- Replacement coverage for Orbit deployment/verification must be evidenced before the historical reference can be removed entirely.

### 2026-08-26 — Upgrade-Aligned Neutral M2M Contract
**Trigger**: User approved all recommendations from the market M2M review.

**What was done**:
- Added `platform/neutral-m2m-intent.schema.json` with domain/network binding, positive amounts, nonce, expiry, idempotency, route constraints, and optional signatures.
- Added `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md` defining versioned capability manifests, evidence/finality semantics, upgrade gates, provider plurality, and economic neutrality.
- Added schema validation tests and wired `test:neutral-m2m-intent` into package scripts.
- Marked the historical gap-to-research mappings as non-authoritative and unavailable unless independently evidenced.

**Key discoveries**:
- The market M2M router is not production authorization: it lacks cryptographic identity, replay protection, expiry, idempotency, asset/network binding, and provider evidence.
- Market economics and protocol defaults must remain client-owned and outside the universal platform.

**Files touched**: `platform/neutral-m2m-intent.schema.json`, `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md`, `scripts/validate_neutral_m2m_intent.test.ts`, `package.json`, `docs/GAPS.md`, `AGENTS.md`

**Gaps identified**:
- A production adapter still requires an approved signature-verification implementation and durable replay store.
- External Gateway/Nexus providers must publish capability and finality fixtures before universal claims can be made.

### 2026-08-26 — Authority Alignment Across Platform and Business
**What was done**:
- Established `conxian-business` as portfolio governance authority for doctrine, OpenSpec, approvals, evidence standards, and repository role policy.
- Explicitly delegated runtime ownership to independently evidenced implementation repositories.
- Aligned platform and business boundaries: no custody, treasury, pricing, yield, trading, or protocol execution in governance/platform layers.
- Relabeled runtime maturity as evidence-scoped and retired Orbit/protocol/product surfaces as active platform dependencies.

**Gaps**:
- External repository owners must independently evidence runtime capabilities and replacement contracts.
- Remote repository changes and branch-policy verification remain owner/environment dependent.

### 2026-08-26 — Platform Economy Rework and Wallet Decoupling
**What was done**:
- Removed wallet/M2M registry dependency from the active platform catalog.
- Added `PLATFORM_ECONOMY_POLICY_2026.md` defining default-free, non-custodial platform economics.
- Added `verify_platform_economy.py` and `check:platform-economy` for fail-closed runtime scanning.
- Added an OpenSpec proposal for wallet decoupling and economic neutrality.

**Gaps**:
- Existing governance and historical adapters still require owner-led migration; they are not silently promoted into platform economics.
- Production signature verification, durable replay storage, and provider capability evidence remain external prerequisites.

### 2026-08-26 — Organization Service Capability Review
**What was done**:
- Classified repositories as core SDK, security SDK, wallet, provider, observation, product, client, governance, neutral platform, protocol, or archived surfaces.
- Added the organization service/capability evidence matrix.
- Confirmed wallet resources are preserved behind an optional SDK boundary.
- Confirmed market economics remain product-owned and Gateway/Nexus remain delegated providers.

**Gaps**:
- External CI, branch protection, Docker/runtime, deployment, rollback, and production evidence require owner-provided verification.
- Legacy platform runtime governance/economic surfaces remain migration-scoped and are not promoted as universal capabilities.

### 2026-08-26 — Organization and Connected Surface Alignment
**What was done**:
- Audited all 15 visible Conxian organization repositories and read-only GitHub governance evidence.
- Corrected the service catalog's invalid schema reference and repository namespace drift.
- Added explicit organization repository roles and archived-state metadata to `platform/services.catalog.json`.
- Added the connected-surface alignment audit and OpenSpec proposal.

**Gaps**:
- Public repository `main` branches currently report no branch protection through the available read-only evidence; organization owners must activate rulesets.
- Deployment, Docker, provider contracts, database schemas/RLS, and live Gateway evidence remain external prerequisites.

### 2026-09-08 — Client Onboarding, System Installation & Unified Installer Specification (G-66 & G-67)
**Trigger**: User requested comprehensive review of system install, setup, management process, client purchasing model, inter-service connectivity, and unified installer architecture.

**What was done**:
- Performed full repository code pull and Knowledge Base pattern scanning (`scripts/kb/detect-patterns.ts`, `scripts/kb/generate-updates.ts`).
- Added OpenSpec proposal and strictly validated spec delta (`openspec/changes/2026-09-08-client-onboarding-and-unified-installer-spec/`).
- Added comprehensive system architecture blueprint `docs/architecture/CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md` detailing client purchases, first-time installation steps, required inputs (Postgres/Neon DB URIs, RPC URLs, KMS keys, M2M API keys), deployment targets (NixOS, Docker Compose, Helm), and inter-service connectivity topologies.
- Registered G-66 (Unified Client System Installer & Provisioning Engine) and G-67 (End-to-End Inter-Service Connectivity Verification Harness) in `docs/GAPS.md` and linked in `docs/README.md`.
- Implemented `services/admin-dashboard/src/lib/support/installer.ts` supporting declarative client config validation, deployment manifest generation, M2M token binding, and an end-to-end 6-point pre-flight connectivity diagnostic harness.
- Added comprehensive unit tests in `services/admin-dashboard/src/tests/installer.test.ts` (all 265 Vitest tests passing).
- Verified all documentation links (`verify_documentation.py`), service catalog (`verify_service_catalog.py`), repository references (`verify_repository_references.py`), platform economy policy (`verify_platform_economy.py`), and system security/hygiene audits (`system_audit.py`, `hardened_audit.py`).

**Key discoveries**:
- Legacy `conxius-orbit` CLI delegation is deprecated and replaced by unified `@conxian/cli` installer tooling.
- Pre-flight diagnostic harness validates 6 asset links (Database, Gateway API, Nexus Glass Node, Bitcoin L1 RPC, Stacks L2 RPC, M2M Token) before system boot to enforce fail-closed runtime safety.

**Files touched**: `docs/architecture/CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md`, `openspec/changes/2026-09-08-client-onboarding-and-unified-installer-spec/proposal.md`, `openspec/changes/2026-09-08-client-onboarding-and-unified-installer-spec/specs/client-onboarding-and-unified-installer/spec.md`, `services/admin-dashboard/src/lib/support/installer.ts`, `services/admin-dashboard/src/tests/installer.test.ts`, `docs/GAPS.md`, `docs/README.md`, `.kb-updates.json`, `.knowledge-store.json`, `AGENTS.md`

## Repository Knowledge Graph (Current)


| Crate | Path | Role |
|-------|------|------|
| `conxius-enclave-sdk` | `../conxius-enclave-sdk` | Production Vault SDK (v2.1.0) — hardware signing, attestation |
| `lib-conxian-core` | `../lib-conxian-core` | Shared protocol primitives (v0.3.3) |
| `conxian-gateway` | `../conxian-gateway` | Runtime orchestration + middleware (v0.1.5) |
| `conxian-nexus` | `../conxian-nexus` | Glass Node proof layer (v0.4.23) |
| `conxius-orbit` | archived compatibility reference | Historical deployment CLI; not an active platform dependency |
| `conxius-wallet` | `../conxius-wallet` | Wallet application |
| `conxian_market` | `../conxian-market` | Market documentation |

## Key References

- **Build**: `cargo build --locked && cargo test --locked && cargo clippy -- -D warnings`
- **CI**: All repos monitored via `conxian-unified-ci.yml` in conxian-business
- **Release**: See `conxius-enclave-sdk/RELEASING.md` for publish workflow
- **Archive**: `docs/archive/AGENTS_archive_session_58.md` (full session history, agent learnings, skills reference)

# 2026-10-19 — Taproot provider evidence boundary

- Preserve G-41 as explicit simulation research; production engine operations and proof verification remain unavailable pending a qualified provider.
- Restore trusted dev promotion policy/template and add negative evidence fixtures.

# Changelog

- Require complete endpoint/credential groups before Nexus, Upstash and Supabase diagnostic probes; report missing names without making partial or anonymous requests. Preserve independent provider and M2M readiness boundaries.

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-12

### Added
- **release**: make the release gate strict and add all-checks hang protection
- **release**: unify docs, changelog, tags, and signing behind one checklist
- **attestations**: add Sigstore keyless signing workflow
- **governance**: audit commit signature verification on branch tips
- **attestations**: pin Ed25519 keys in a trust root and gate CI on verification
- **promotion**: sovereign machine-gated auto-promotion
- **promotion**: sovereign machine-gated auto-promotion
- **promotion**: sovereign machine-gated auto-promotion
- **promotion**: sovereign machine-gated auto-promotion
- **governance**: enforce anchor families + record finality/staleness constants
- **governance**: verify binding action signatures (ed25519 + secp256k1)
- **offers**: publish the derivation so a surface can read it
- **platform**: attest operational capability and tier offers by consequence
- **platform**: derive offers from capability evidence instead of declaring them
- **governance**: declare governance provider boundary with fail-closed slots
- **cli**: unified installer package, doctor, and client support boundary
- **dashboard**: capability lifecycle display and service change gates
- **platform**: provider capability contract, KB integrity, org alignment
- **fdc3**: match connector AppD version 0.2.0
- **fdc3**: version the expanded AppD
- **fdc3**: align AppD with connector view and channel support
- **fdc3**: attach connector to user and app channels
- **fdc3**: listen for the remaining standard view intents
- **fdc3**: proxy StartPayment to the Gateway translation ingress
- **fdc3**: add deployable connector web app and AppD launch surface
- **fdc3**: standards-correct resolver and App Directory endpoints
- **policy**: sanction agent/ and openhands/ as ordinary dev routes
- ingest bounded provider registration evidence without qualification claims
- define managed Nexus deployment contract ([#1420](https://github.com/Conxian/conxius-platform/pull/1420))
- **m2m**: add Neon Postgres backend for the service-key registry (#1372) ([#1403](https://github.com/Conxian/conxius-platform/pull/1403))
- **settlement-engine**: wire @conxian/market-sdk orchestration (G3) ([#1364](https://github.com/Conxian/conxius-platform/pull/1364))
- **ark**: initiate Ark V-UTXO protocol engine (G-23) ([#1324](https://github.com/Conxian/conxius-platform/pull/1324))
- **kb-sentinel**: implement Knowledge Store & OpenSpec alignment diagnostic engine (G-71) ([#1317](https://github.com/Conxian/conxius-platform/pull/1317))
- **ctusd**: implement ctUSD DLC stablecoin engine and spec (G-22) ([#1314](https://github.com/Conxian/conxius-platform/pull/1314))
- enhance auth scaffolding, deploy validation & derived keys
- **g-70**: implement submodule health and sync engine
- **opcat**: implement OP_CAT BIP-347 covenant engine (G-15) ([#1299](https://github.com/Conxian/conxius-platform/pull/1299))
- **opvault**: implement OP_VAULT BIP-345 covenant engine (G-54) ([#1298](https://github.com/Conxian/conxius-platform/pull/1298))
- **musig2**: harden multi-party signature aggregation engine (G-11)
- **lightning**: implement Lightning Async Payments engine (G-53)
- **installer**: enrich pre-flight diagnostic status with component versioning
- **kb**: update knowledge store with pattern detection insights
- **silent-payments**: implement G-05 production engine features & unit test suite ([#1284](https://github.com/Conxian/conxius-platform/pull/1284))
- **musig2**: implement MuSig2 aggregation engine and test suite (G-10) ([#1283](https://github.com/Conxian/conxius-platform/pull/1283))
- **platform**: client onboarding, system install & unified installer spec (G-66 & G-67)
- **ci**: implement missing validation scripts for Issue #1082
- **m2m**: enhance CONXIAN_API_TOKEN with rotation, rate limits & config export
- **m2m**: implement CONXIAN_API_TOKEN management & spec (G-65)
- **m2m**: implement CONXIAN_API_TOKEN management & spec (G-65)
- **m2m**: implement CONXIAN_API_TOKEN management & spec (G-65)
- **m2m**: implement CONXIAN_API_TOKEN management & spec (G-65)
- **m2m**: implement CONXIAN_API_TOKEN management & spec (G-65)
- **bitvmx**: implement G-64 fail-closed execution engine and sync research docs
- **erp**: expand G-55 ERP simulation & deduplicate KB automation
- **g-05**: implement silent payments BIP-352 scaffolding and tests ([#1248](https://github.com/Conxian/conxius-platform/pull/1248))
- update organization and connected surface alignment documentation
- enhance provider status checks and introduce request handling
- introduce live provider connection alignment and status API
- rename control-plane to platform in CI/CD docs and workflows
- update dashboard layout and status page styling, navigation, and content
- disable secret provisioning in API and update settings page UI
- add Conxian Labs domain runbook and remediation proposal
- add ITIL 4 connection review and admin dashboard connections page
- add service fabric layout and components for admin dashboard
- enhance admin dashboard styling and add RealityStatus component
- introduce global CSS variables and update layout styling
- add organization service capability review and update documentation links
- introduce wallet SDK boundary and verification contract
- rework platform economy, remove wallet dependency, add new economic policy docs
- update admin dashboard blueprint validation checks
- establish authority alignment and governance for portfolio and runtime
- implement neutral M2M contract upgrade and schema validation
- clear external repositories and update service validation logic
- deprecate Orbit CLI and document Gateway decentralization
- add page and organization surface audit documentation and update README
- update CI/CD baseline and gap analysis documentation with owner evidence requirements
- add cross-repo platform readiness audit and update docs links
- implement live data remediation and retirement actions
- add service catalog validation and audit documentation
- streamline steward dashboard API and error handling
- align organization repositories with PaaS blueprint and update documentation
- update API and dashboard fetch logic for error handling and standardized metrics route
- add error handling and default maps in metrics service
- make launch and community endpoints public read-only
- add audit follow-up and update dependency check alias
- update health checks and resolve Next.js module warning post-audit
- add CI workflow remediation proposal for dependency policy and duplicate coverage
- **kb**: Knowledge Base Self-Evolution Test Suite & Research Expansion (G-60 to G-63) ([#1234](https://github.com/Conxian/conxius-platform/pull/1234))
- **frost**: add test suite and update KB gap mapping for G-14 FROST ([#1233](https://github.com/Conxian/conxius-platform/pull/1233))
- **governance**: standardize pull request template and review baseline ([#1230](https://github.com/Conxian/conxius-platform/pull/1230))
- **governance**: add CJCS types and SLA enforcer, wire to lib-conxian-core
- **observation**: add founder-rights revenue evidence contract ([#1197](https://github.com/Conxian/conxius-platform/pull/1197))
- **swarm**: implement agent coordination protocol ([#1195](https://github.com/Conxian/conxius-platform/pull/1195))
- **m2m**: add atomic service key rotation ([#1194](https://github.com/Conxian/conxius-platform/pull/1194))
- **auth**: add JWT-based M2M authentication ([#1193](https://github.com/Conxian/conxius-platform/pull/1193))
- add automatic agent discovery protocol ([#1188](https://github.com/Conxian/conxius-platform/pull/1188))
- implement G-55 Enterprise ERP Simulation & Programmable Mock Engines ([#1169](https://github.com/Conxian/conxius-platform/pull/1169))
- Complete founder rights research and analysis
- Add Conxian protocol research and founder rights
- Update GitHub issues with org-wide alignment
- Add org repo alignment - repos are far ahead
- Add comprehensive Bitcoin L2 research for production alignment
- **security**: Enhanced org ruleset verification for Issue #854 ([#1166](https://github.com/Conxian/conxius-platform/pull/1166))
- implement self-evolving knowledge base system
- implement native M2M authentication
- implement contributor claim ledger and activation policy ([#1159](https://github.com/Conxian/conxius-platform/pull/1159))

### Fixed
- **promotion**: clamp sub-12 dwell config to the 12h floor
- **promotion**: restore fail-closed dwell floor and make soak risk-aware
- **release**: tolerate superseded checks and document ruleset step
- **release**: bump version manifests during release prep
- **release**: keep lifecycle control gate in checklist template
- **babylon**: wire live staking-index client ([#1691](https://github.com/Conxian/conxius-platform/pull/1691))
- **deps**: pin dashboard Next manifest to the installed 16.4.6
- **deps**: align Next override with dashboard manifest
- **release**: make hygiene gate check pyproject, README and CHANGELOG ([#1726](https://github.com/Conxian/conxius-platform/pull/1726))
- **ci**: resolve the repository from the first two path segments
- **deps**: enforce the estate licence policy
- **ci**: pin pnpm 12.21.0 to match the org LTS
- **ci**: use pull_request_target so Dependabot auto-merge gets ORG_RECONCILE_PAT
- **governance**: repoint taxonomy publisher to governance-provider home
- **guard**: a custody prohibition is not a custody claim
- guard mock ERP sync tool against production databases
- **cli**: a missing M2M token is a finding, not a crash
- **adapters**: fail closed on missing bridge and declared metrics
- **erp**: fail closed and wire the read-only ERPNext bridge
- **release**: gate tag publication on version manifests
- **ci**: require review attestation and restore the 12-hour dwell floor
- **promotion**: restore the 12-hour staged dwell default
- **governance**: read the real taxonomy lock key and run the slot tests in CI
- **governance**: read the real taxonomy lock key and run the slot tests in CI
- **tests**: mock publish() as Promise<string>[] not Promise<string[]>
- **tests**: drop unsound tuple cast in NWC publish spy assertion
- **kb**: make the store gate dependency-free for CI
- **gate**: remove rogue 'jules' prefix and checklist exemptions
- **policy**: allow work/ branches in the dev promotion route
- read main document in dependency-consistency check
- **fdc3**: describe Gateway translation, not payment execution
- **fdc3**: do not advertise unimplemented GetUser in AppD
- **issue-template**: default to state:qualified, not state:intake
- **ci**: route kb-evolution PRs to dev through the promotion gate
- **admin-dashboard**: repair the build and the two gates it was hiding
- **installer**: emit every secret the gateway needs to boot
- **installer**: probe /api/v1/health, the path the gateway serves
- **installer**: probe real endpoints and fail closed in pre-flight diagnostics
- **platform**: make the secret-filename gate content-aware for config files
- **platform**: drop the removed 'routes' field from the elizaos plugin
- **platform**: reconcile the provider-manifest consumer with the current producer contract
- **docs**: correct the issue-template relative link in the business-ops doc
- **platform**: harden logger and telemetry against log injection
- **audit**: drop remark naming the retired conxian-ui service
- **kb**: make the self-evolution PR step resilient to missing labels
- **privacy**: redact internal infrastructure identifiers
- **ci**: run the CI baseline on staged so 'ci / validate' is produced
- **status**: classify HTTP 429 as rate-limited, not an outage
- **platform**: force glob 14.0.2 to clear GHSA-3g3m-2fjr-6pw4
- **platform**: make service-fabric state class explicit
- **platform**: harden claim-ledger entry lookup against prototype pollution
- **admin-dashboard**: fail closed on unprobed gateway health and BIP-352 tweak
- **admin-dashboard**: fail closed on BIP-322 verification and PSBT signing
- **promotion**: reject incomplete dwell output in PR gate
- **promotion**: enforce staged dwell in required main PR check
- **promotion**: reject incomplete dwell output in PR gate
- **promotion**: enforce staged dwell in required main PR check
- **promotion**: enforce immutable staged dwell evidence
- **promotion**: add fail-closed staged dwell validator
- **ci**: bump CircleCI node executor to cimg/node:24.13.0 (org standard)
- **ci**: remove unused imports flagged by github-code-quality
- **ci**: remove unused imports flagged by github-code-quality
- **ci**: stop stale-branch review reporting a bogus `origin` candidate
- **ci**: restore staged->main dwell (soak) gate at 12h
- **ci**: stop stale-branch review reporting a bogus `origin` candidate
- **ci**: restore staged->main dwell (soak) gate at 12h
- **ci**: stop auto-promotion from mutating immutable candidate refs
- **ci**: read overrides from pnpm-workspace.yaml (single source of truth)
- **pnpm**: restore pnpm.overrides mirror in package.json
- **domain-map**: align admin-dashboard to bos.conxian-labs.com (control plane)
- **deps**: align Next patch override and workspace lock
- **platform**: keep Taproot research explicit and require qualified provider ([#1447](https://github.com/Conxian/conxius-platform/pull/1447))
- require complete provider configuration before diagnostic reads ([#1461](https://github.com/Conxian/conxius-platform/pull/1461))
- redact environment preflight diagnostics ([#1459](https://github.com/Conxian/conxius-platform/pull/1459))
- align provider liveness with Gateway route and evidence scope
- **runtime**: align dashboard image and verify registry initialization ([#1442](https://github.com/Conxian/conxius-platform/pull/1442))
- **governance**: bind immutable promotion evidence to actual PR heads ([#1441](https://github.com/Conxian/conxius-platform/pull/1441))
- **deps**: align Next override and lockfile for consolidated upgrades ([#1431](https://github.com/Conxian/conxius-platform/pull/1431))
- **governance**: reject empty Mainnet evidence packs ([#1413](https://github.com/Conxian/conxius-platform/pull/1413))
- **governance**: restore strict branch-promotion policy ([#1399](https://github.com/Conxian/conxius-platform/pull/1399))
- **docker**: bump admin-dashboard base image to node:24-slim ([#1370](https://github.com/Conxian/conxius-platform/pull/1370))
- **policy**: close direct-to-main/staged loopholes ([#1340](https://github.com/Conxian/conxius-platform/pull/1340))
- **ci**: enhance verify_org_security.py resilience in non-interactive environments
- **security**: harmonize service-level gitignore rules and artifact tracking checks
- **security**: sanitize test fixtures and deliver unified client system installer (G-66 & G-67)
- **security**: sanitize test fixtures and deliver unified client system installer (G-66 & G-67)
- **security**: sanitize test fixtures to remediate secret scanner flags and implement G-66/G-67 installer engine
- **scripts**: graceful org readiness check
- **platform**: allowlist domain service map and platform manifest in economy verification
- **hygiene**: harden ignore rules, python dependencies, and audit tooling ([#1229](https://github.com/Conxian/conxius-platform/pull/1229))
- **governance**: align CJCS types with actual lib-conxian-core schema
- sync pnpm.overrides.next with Dependabot bump (15.5.18→16.2.12) ([#1211](https://github.com/Conxian/conxius-platform/pull/1211))
- **docs**: enforce validator repository boundaries ([#1203](https://github.com/Conxian/conxius-platform/pull/1203))
- **settlement**: harden verifier evidence boundaries ([#1198](https://github.com/Conxian/conxius-platform/pull/1198))
- **settlement**: fail closed verifier boundaries ([#1196](https://github.com/Conxian/conxius-platform/pull/1196))
- harden agent discovery path validation ([#1189](https://github.com/Conxian/conxius-platform/pull/1189))
- **ci**: remediate post-merge discovery validation ([#1190](https://github.com/Conxian/conxius-platform/pull/1190))
- Update founder rights with launch survival model
- Clarify Conxian is routing-only platform, not DeFi
- KB verification - correct metrics and fix claims ledger contradiction
- update KB workflow to use pnpm instead of npm
- **#856**: align package versions with GitHub release v0.2.5 ([#1151](https://github.com/Conxian/conxius-platform/pull/1151))

### Changed
- **support**: migrate BIP-322 and Solver modules to structured logger

### Security
- harden gitignore rules and credential containment boundaries ([#1392](https://github.com/Conxian/conxius-platform/pull/1392))
- harden gitignore rules and audit checks for sensitive M2M artifacts

### Documentation
- **attestations**: add verification guide and key registry
- **bitvm3**: add signed paper-alignment attestation for IACR 2026/933
- **dao**: record that the client-owned boundary is machine-enforced
- record the verified post-deployment outcome of the preflight audit
- record the 2026-11-30 live connectivity preflight
- **support**: align public support with open-source best effort
- **dao**: adopt the market leader per layer, withdraw the Clarity DAO build
- **ops**: require a merge commit for promotion PRs and check staged topology
- **contributing**: record enforced branch prefixes and promotion lane
- **openspec**: propose promotion review control hardening
- **audit**: vault asset audit + gap-register corrections
- **audit**: org-wide asset and deployment audit
- **agents**: correct gateway framework (Axum) and Rust floor (1.100.0)
- **agents**: update Stacks readiness to 4.x / Epoch 4.1
- **fdc3**: record versioned connector deployment
- **fdc3**: record channel-enabled connector deployment
- **fdc3**: record current connector deployment
- **fdc3**: record current connector deployment version
- **fdc3**: record connector proxy deployment and GetUser boundary
- **fdc3**: align AppD description with connector boundary
- **fdc3**: map FDC3 3.0 capabilities across Conxian
- **fdc3**: record connector deployment
- remove retired Linear references from the session operating model
- align MSRV with canonical LTS pin (1.99.1)
- **conxius-platform**: adopt the org business-operations workflow
- **platform**: mark the Orbit CLI contract as archived/compatibility
- **agents**: update conxius-enclave-sdk reference v2.0.17 -> v2.1.0
- **openspec**: define fail-closed staged dwell evidence
- **agents**: mark conxian.github.io archived in layer map
- refresh stale audit notices (verified baseline, closed-epic banners)
- **architecture**: expand research on decentralized systems production readiness & business opportunities
- **architecture**: expand research on decentralized systems production readiness & business opportunities
- correct stale Gateway secret-count agent guidance ([#1453](https://github.com/Conxian/conxius-platform/pull/1453))
- **ops**: document the direct preflight conformance command
- **governance**: align READMEs and quality verification commands
- **governance**: align READMEs and quality verification commands
- **governance**: align READMEs and quality verification commands
- reconcile repository taxonomy to current org inventory ([#1408](https://github.com/Conxian/conxius-platform/pull/1408))
- add org repository status to AGENTS.md (#1167) ([#1402](https://github.com/Conxian/conxius-platform/pull/1402))
- **research**: expand strategic analysis & turnkey framework (CON-1317) ([#1394](https://github.com/Conxian/conxius-platform/pull/1394))
- scrub stale 'Global Liquidity Mesh' + 'Risk Oracle' (universal infra) ([#1379](https://github.com/Conxian/conxius-platform/pull/1379))
- mark WHITEPAPER.md superseded by conxian-business TECHNICAL_WHITEPAPER.md
- complete Conxian master reconnaissance and protocol surface review
- enforce domain routing firewall and update master architecture review
- **governance**: align monorepo support policy and service READMEs ([#1288](https://github.com/Conxian/conxius-platform/pull/1288))
- synchronize gap scoring matrix and knowledge base store ([#1286](https://github.com/Conxian/conxius-platform/pull/1286))
- add bounty policy (code-scoped, first-valid-wins, no human-gate bounties) ([#1282](https://github.com/Conxian/conxius-platform/pull/1282))
- align Rust toolchain floor with Session 63 (1.98.1) ([#1279](https://github.com/Conxian/conxius-platform/pull/1279))
- **kb**: update knowledge store and pattern detection metrics
- bump SDK v2.0.16 -> v2.0.17 and core v0.3.2 -> v0.3.3 in AGENTS.md
- **agents**: align nexus version to v0.4.23
- add org-wide functionality map & audit and align container start binding ([#1246](https://github.com/Conxian/conxius-platform/pull/1246))
- add new full platform operations audit documentation
- trim AGENTS.md (2099→40 lines), archive session log
- **kb**: add CI/CD context, SDK wire architecture (Session 47)
- align repository guidance and validation ([#1204](https://github.com/Conxian/conxius-platform/pull/1204))
- **ci**: validate active documentation ([#1202](https://github.com/Conxian/conxius-platform/pull/1202))
- clarify revenue authority and payout gates ([#1192](https://github.com/Conxian/conxius-platform/pull/1192))
- **openspec**: hand off revenue automation policy (#1164) ([#1191](https://github.com/Conxian/conxius-platform/pull/1191))
- add business repo alignment document
- add self-evolving KB to critical gaps
- comprehensive AGENTS.md update
- update Key Gaps with new issues and progress
- add agent onboarding references to AGENTS.md
- add agent onboarding guide, session continuity, and skill
- align AGENTS.md KB with verified repo state

### CI
- enforce the estate licence policy from one definition
- **hygiene**: run on PRs into staged so 'Adapter Boundary Guard' can report
- fix dependabot auto-merge (scheduled sweep, checks-gated)
- auto-merge green Dependabot PRs (checks-gated)
- **gates**: install cryptography so provider signature verification can run
- **auto-promotion**: use merge-tree for non-destructive conflict probe
- **auto-promotion**: use merge-tree for non-destructive conflict probe
- **auto-promotion**: use merge-tree for non-destructive conflict probe
- **auto-promotion**: fail fast on merge conflicts instead of publishing unmergeable candidate
- **auto-promotion**: fail fast on merge conflicts instead of publishing unmergeable candidate
- **auto-promotion**: fail fast on merge conflicts instead of publishing unmergeable candidate
- **circleci**: onboard the suite to Smarter Testing
- **circleci**: use CircleCI's own cimg images (git, sudo, pinned toolchain)
- **circleci**: add the free second lane so the org is never down to one CI
- **gitlab**: node 26 (the repos require >=26 <27) and npm-installed pnpm
- add GitLab CI (free lane) after the GitHub Actions billing lock
- **auto-promotion**: disable auto-merge; require manual review ([#1411](https://github.com/Conxian/conxius-platform/pull/1411))
- **auto-promotion**: add staged->main minimum dwell (soak) gate ([#1368](https://github.com/Conxian/conxius-platform/pull/1368))
- autopull (sync-before-merge) promotion ([#1361](https://github.com/Conxian/conxius-platform/pull/1361))
- **dependabot**: target dev branch (policy: dependabot -> dev) ([#1357](https://github.com/Conxian/conxius-platform/pull/1357))
- adopt merge-commit promotions + retry auto-merge + clear stale refs
- auto-merge promotion PRs (forward-only automation) ([#1335](https://github.com/Conxian/conxius-platform/pull/1335))
- enforce main rejects direct merges (branch promotion policy) ([#1334](https://github.com/Conxian/conxius-platform/pull/1334))
- run required-check workflows on all PRs (unblock docs-only PRs) ([#1281](https://github.com/Conxian/conxius-platform/pull/1281))
- **security**: update .gitguardian.yaml ignored_matches for mock test token
- **security**: update .gitguardian.yaml ignored_matches for mock test token
- verify full-system integration pipeline execution ([#1237](https://github.com/Conxian/conxius-platform/pull/1237))
- verify full-system integration pipeline execution ([#1236](https://github.com/Conxian/conxius-platform/pull/1236))

### Tests
- **bitvm**: cover unavailable/clock/tap guards and add signed attestation
- classify provider liveness over a real local HTTP endpoint
- real nostr-tools NWC event construction (isolate relay publish only)
- **cli**: isolate the suite from ambient CONXIAN_* variables
- **gate**: align promotion tests with system-gated evidence format
- **promotion**: cover staged dwell boundaries

### Maintenance
- **deps**: bump the production-dependencies group across 3 directories with 6 updates
- **deps-dev**: bump the dev-dependencies group across 1 directory with 2 updates
- **deps**: bump the github-actions group with 2 updates
- **deps**: bump the production-dependencies group across 1 directory with 3 updates
- **deps-dev**: bump the dev-dependencies group across 4 directories with 3 updates
- **deps**: bump anchore/sbom-action
- **dwell**: promote relaxed staged-dwell validator to dev (owner: relax dwell)
- retrigger promotion policy with checklist
- retrigger promotion policy after PR body update
- **kb**: refresh knowledge store after the CLI package landed
- **dwell**: relax staged->main dwell floor to 0 (temporary)
- **gate**: upgrade promotion evidence pack to system-gated format
- **ci**: relax staged->main dwell gate for org-wide promotion alignment
- **deps**: bump actions/dependency-review-action
- **deps**: bump the production-dependencies group across 4 directories with 7 updates
- **toolchain**: align CI images and Node to LTS 2026-11-22
- **toolchain**: bump pnpm 11.28.9 -> 12.21.0 (LTS re-lock 2026-11-22)
- **db**: upgrade compose PostgreSQL to 19 and move volume mount
- **deps**: bump the production-dependencies group across 4 directories with 5 updates
- **deps-dev**: bump the dev-dependencies group across 1 directory with 2 updates
- **deps**: bump peter-evans/create-pull-request
- **lts**: align the dependency-consistency gate with the approved TypeScript 7.0.2 upgrade
- **deps**: bump to latest
- **versions**: lock to the latest LTS (Node 26) and prevent drift
- **governance**: team-based, worker-agnostic CODEOWNERS
- **governance**: team-based, worker-agnostic CODEOWNERS
- **governance**: team-based, worker-agnostic CODEOWNERS
- **ci**: accept proof/ branch prefix for outside Proof Guild contributions
- **deps-dev**: bump jsdom in /services/admin-pulse-bos
- **deps-dev**: bump jsdom from 30.1.3 to 31.0.0
- **deps-dev**: bump the dev-dependencies group across 1 directory with 2 updates
- **deps**: bump the github-actions group with 3 updates
- **deps**: bump the production-dependencies group across 3 directories with 6 updates
- **deps-dev**: bump the dev-dependencies group across 3 directories with 1 update
- **promotion**: actionable update-branch error in immutable-candidate policy
- **deps**: bump fast-uri override to 3.1.9
- **deps**: bump brace-expansion override to 5.0.12
- **deps**: regenerate lockfile for pnpm.overrides bump
- **deps**: add pnpm overrides to patch critical/high dependabot alerts
- **pnpm**: bump to 11.28.9 (11.13.0 is a broken release)
- **pnpm**: migrate to pnpm 11.13.0; move overrides to pnpm-workspace.yaml
- **deps**: bump lucide-react
- **deps**: bump the production-dependencies group across 1 directory with 6 updates
- **deps-dev**: bump vite
- **deps**: bump actions/setup-python
- **deps**: bump the production-dependencies group across 4 directories with 10 updates ([#1466](https://github.com/Conxian/conxius-platform/pull/1466))
- **deps-dev**: bump @playwright/test from 1.64.0 to 1.64.1 in the dev-dependencies group across 1 directory ([#1465](https://github.com/Conxian/conxius-platform/pull/1465))
- **deps**: bump the production-dependencies group across 1 directory with 9 updates
- **deps-dev**: bump the dev-dependencies group across 3 directories with 3 updates
- **deps**: bump the github-actions group with 3 updates
- **deps-dev**: bump the dev-dependencies group across 3 directories with 2 updates ([#1385](https://github.com/Conxian/conxius-platform/pull/1385))
- **deps**: bump anchore/sbom-action from 0.24.2 to 0.24.3 in the github-actions group ([#1384](https://github.com/Conxian/conxius-platform/pull/1384))
- **toolchain**: bump pnpm 9.15.5 -> 10.28.0 + node engine >=24 ([#1375](https://github.com/Conxian/conxius-platform/pull/1375))
- **toolchain**: .circleci/config.yml cimg/node:22.14 -> cimg/node:24.13.0 ([#1373](https://github.com/Conxian/conxius-platform/pull/1373))
- repoint dangling CODEOWNERS teams to @Conxian/conxian-admin
- **deps-dev**: bump the dev-dependencies group across 3 directories with 3 updates ([#1319](https://github.com/Conxian/conxius-platform/pull/1319))
- **deps**: bump the production-dependencies group across 1 directory with 8 updates ([#1313](https://github.com/Conxian/conxius-platform/pull/1313))
- **deps**: bump docker/setup-buildx-action from 4.3.0 to 4.4.1 in the github-actions group ([#1308](https://github.com/Conxian/conxius-platform/pull/1308))
- **deps-dev**: bump the dev-dependencies group across 3 directories with 1 update
- **deps**: bump the production-dependencies group across 4 directories with 12 updates ([#1290](https://github.com/Conxian/conxius-platform/pull/1290))
- **deps-dev**: bump the dev-dependencies group across 3 directories with 2 updates ([#1292](https://github.com/Conxian/conxius-platform/pull/1292))
- **deps**: bump nodemailer from 9.0.3 to 10.0.0 ([#1271](https://github.com/Conxian/conxius-platform/pull/1271))
- remove deprecated conxian-ui service from docker-compose
- **deps-dev**: bump the dev-dependencies group across 3 directories with 3 updates
- **deps-dev**: bump vitest from 4.1.10 to 5.0.0
- **deps**: bump pnpm/action-setup in the github-actions group
- **ci**: migrate to Node 24
- **deps-dev**: bump the dev-dependencies group across 3 directories with 2 updates
- **deps**: bump the github-actions group with 2 updates
- **deps-dev**: bump vite from 8.2.1 to 8.2.2 in the dev-dependencies group across 1 directory ([#1239](https://github.com/Conxian/conxius-platform/pull/1239))
- **deps**: bump docker/setup-buildx-action from 4.2.0 to 4.3.0 in the github-actions group ([#1238](https://github.com/Conxian/conxius-platform/pull/1238))
- **ci**: standardize Vitest configs to .mts for native ESM loader ([#1235](https://github.com/Conxian/conxius-platform/pull/1235))
- **deps-dev**: update requests requirement from >=2.31.0 to >=2.34.2 in the python-dependencies group ([#1231](https://github.com/Conxian/conxius-platform/pull/1231))
- **deps-dev**: bump the dev-dependencies group across 3 directories with 2 updates ([#1226](https://github.com/Conxian/conxius-platform/pull/1226))
- **deps**: bump the github-actions group with 2 updates ([#1225](https://github.com/Conxian/conxius-platform/pull/1225))
- **deps**: bump production dependencies
- **deps**: pnpm update to resolve Dependabot vulnerabilities
- **deps-dev**: bump the dev-dependencies group across 3 directories with 4 updates ([#1218](https://github.com/Conxian/conxius-platform/pull/1218))
- promote staged → main (CircleCI pipeline config) ([#1215](https://github.com/Conxian/conxius-platform/pull/1215))
- **deps**: bump next from 15.5.18 to 16.2.12
- **deps**: bump next in admin-dashboard
- **deps**: bump the production-dependencies group across 3 directories with 3 updates ([#1206](https://github.com/Conxian/conxius-platform/pull/1206))
- **deps-dev**: bump jsdom from 29.1.1 to 30.0.0 in /services/admin-pulse-bos ([#1210](https://github.com/Conxian/conxius-platform/pull/1210))
- **deps-dev**: bump jsdom from 29.1.1 to 30.0.0 ([#1207](https://github.com/Conxian/conxius-platform/pull/1207))
- **deps-dev**: bump the dev-dependencies group across 3 directories with 2 updates ([#1205](https://github.com/Conxian/conxius-platform/pull/1205))
- **license**: align package metadata ([#1199](https://github.com/Conxian/conxius-platform/pull/1199))
- **deps-dev**: bump typescript from 6.0.3 to 7.0.2 in /services/elizaos-plugin-conxian ([#1186](https://github.com/Conxian/conxius-platform/pull/1186))
- **deps-dev**: bump typescript from 6.0.3 to 7.0.2 in /services/admin-pulse-bos ([#1185](https://github.com/Conxian/conxius-platform/pull/1185))
- **deps-dev**: bump typescript from 6.0.3 to 7.0.2 ([#1179](https://github.com/Conxian/conxius-platform/pull/1179))
- **deps**: bump next from 15.5.18 to 16.2.11 ([#1178](https://github.com/Conxian/conxius-platform/pull/1178))
- **deps-dev**: bump jsdom from 26.1.0 to 29.1.1 in /services/admin-pulse-bos ([#1184](https://github.com/Conxian/conxius-platform/pull/1184))
- **deps-dev**: bump @vitejs/plugin-react from 4.7.0 to 6.0.4 ([#1177](https://github.com/Conxian/conxius-platform/pull/1177))
- **deps-dev**: bump jsdom from 26.1.0 to 29.1.1 ([#1180](https://github.com/Conxian/conxius-platform/pull/1180))
- **deps**: bump the production-dependencies group across 3 directories with 4 updates ([#1176](https://github.com/Conxian/conxius-platform/pull/1176))
- **deps**: bump the dashboard-dependencies group across 1 directory with 3 updates ([#1170](https://github.com/Conxian/conxius-platform/pull/1170))
- **deps-dev**: bump the dev-dependencies group with 3 updates ([#1171](https://github.com/Conxian/conxius-platform/pull/1171))
- **deps-dev**: bump the elizaos-dependencies group in /services/elizaos-plugin-conxian with 2 updates ([#1153](https://github.com/Conxian/conxius-platform/pull/1153))
- **deps**: bump the production-dependencies group with 3 updates ([#1173](https://github.com/Conxian/conxius-platform/pull/1173))
- **deps**: bump the github-actions group across 1 directory with 12 updates ([#1174](https://github.com/Conxian/conxius-platform/pull/1174))
- update session log - TAVILY secret confirmed set
- **deps**: bump the production-dependencies group with 4 updates ([#1157](https://github.com/Conxian/conxius-platform/pull/1157))
- **deps**: bump the github-actions group with 2 updates ([#1155](https://github.com/Conxian/conxius-platform/pull/1155))

### Other
- attest 4 operational capabilities via signed manifest + rotate trust root
- Potential fix for pull request finding 'Scan for AI applications'
- PROMOTION:DEV->STAGED — 2026-10-28 — 09a6e224da7a (#1479)
- PROMOTION:DEV->STAGED — 2026-10-20 — fe063542b16a (#1469)
- PROMOTION:DEV->STAGED — 2026-10-19 — 61c91f49728a (#1457)
- PROMOTION:DEV->STAGED — 2026-10-13 — 62f978c7d927 (#1421)
- PROMOTION:DEV->STAGED — 2026-10-10 — 927e581700f2 (#1416)
- PROMOTION:DEV->STAGED — 2026-10-08 — 7c99f4ff8e87 (#1406)
- Fix build hygiene and suppress Turbopack dynamic tracing warnings (#1381)
- PROMOTION:STAGED->MAIN — 2026-10-02 — 897a13a36b53 (#1352)
- PROMOTION:STAGED->MAIN — 2026-10-02 — a99b1f746ac4 (#1351)
- PROMOTION:DEV->STAGED — 2026-10-02 — 9e8eb3ee9496 (#1349)
- PROMOTION:STAGED->MAIN — 2026-09-30 — bc3d63fba292 (#1345)
- PROMOTION:STAGED->MAIN — 2026-09-30 — 3248153b24f3 (#1344)
- PROMOTION:DEV->STAGED — 2026-09-30 — 0aa1fc59a37a (#1343)
- PROMOTION:STAGED->MAIN — 2026-09-30 — 2063fcaac21e (#1341)
- PROMOTION:STAGED->MAIN — 2026-09-30 — 0cf5e1830ac2 (#1337)
- PROMOTION:STAGED->MAIN — 2026-09-30 — imapflow 2.x + CI validation scripts (manual, conflict-resolved) (#1333)
- remediate make auth to generate production secrets
- Install Vercel Web Analytics
- Expand Phase 7 research and complete D-04 logging migration (#1260)
- init
- Align docs/archive/ with Historical Context Lane Policy (#1228)
- Resolve Visibility Boundary Documentation Gap and Harden Multi-Layered Gitignores (#1224)
- Add missing OpenSpec delta spec for documentation validation (#1217)
- Configure testing and implement unit tests for SovereignFinancialOffice (#1175)
- Upgrade Node.js version in kb-evolution workflow
- Improve Monorepo Governance and Documentation Alignment (#1152)

### Notes
### Fixed
- **Babylon staking metrics**: replace declared-only values with a read-only `/v2/stats` staking-index client. Metrics are labelled `data_source="live"` only after a validated fetch (TVL + APR), `is_healthy()` probes the client, and any fetch failure falls back to declared reference values (#1691).
- Keep production environment preflight diagnostics redacted while preserving all existing validation and failure gates; add black-box canary regression tests and scoped CI.
- **Provider liveness evidence**: Probe Gateway at `/api/v1/health`, reject redirects and ambiguous endpoint URLs, withhold response bodies, and distinguish HTTP liveness from operation and production qualification.
- **Next.js Turbopack Dynamic Tracing Build Warnings**: Added `/*turbopackIgnore: true*/` annotations to dynamic `path.resolve` calls in `services/admin-dashboard/src/lib/support/m2mKeyStore.ts`, `services/admin-dashboard/src/lib/sidl/stateStore.ts`, and `services/admin-dashboard/src/lib/governance/claims.ts`, suppressing project tracing warnings for a 100% clean production build.
- **Root Ignore Rules & CI Hygiene**: Hardened root `.gitignore` with `out/`, `coverage/`, `.turbo/`, and `*.tmp` patterns to prevent untracked build artifacts or temporary files across workspace packages.

### Added
- **ctUSD DLC Stablecoin Engine (G-22)**: Implemented production ctUSD DLC-backed stablecoin engine in `services/admin-dashboard/src/lib/support/ctusd.ts`, OpenSpec specification in `openspec/changes/2026-07-04-ctusd-dlc-stablecoin/specs/ctusd-dlc-stablecoin.spec.md`, BFF API route in `services/admin-dashboard/src/app/api/v1/ctusd/vaults/route.ts`, and Vitest test suite in `services/admin-dashboard/src/tests/ctusd.test.ts` covering vault lifecycle, 3-of-5 oracle threshold attestations, 150% collateral ratios, liquidations, and stability fees.
- **Conxian GitHub Baseline Review Audit**: Completed comprehensive platform review against the Conxian GitHub review baseline covering security exposure (ZSE pass), tracked artifacts (0 tracked build outputs or secrets), ignore rules/CI hygiene, root/service governance compliance, and documentation alignment.
- **BitVM3 & Nova Recursive Proof Research (G-55)**: Documented recursive rollup aggregation and SNARK proof folding mechanics in `FULL_STACK_BITCOIN_RESEARCH.md` and `BITVMX_RESEARCH.md`.
- **Technical Debt Burn-Down (D-04)**: Completed logging migration in `services/admin-dashboard/src/lib/support/imap-worker.ts` and updated `DEBT_INVENTORY.md`.
- **Org-Wide Functionality Map & Audit Report**: Published `docs/architecture/ORG_WIDE_FUNCTIONALITY_MAP_AND_AUDIT.md` covering all 6 Neon cloud database projects (`corelibs`, `Software dev kit`, `Business Operating System`, `market`, `Gateway`, `Conxian Nexus`), Render web hosting services, monorepo service taxonomy, 39+ BFF API routes, and Phase 7 strategic anchor status.
- **Render & Container Host Binding Alignment**: Configured `services/admin-dashboard/package.json` start script with explicit `-H ${HOSTNAME:-0.0.0.0} -p ${PORT:-3001}` host binding and updated `scripts/maintenance/hardened_audit.py` to audit start script compliance.
- **Knowledge Base Self-Evolution Ingestion**: Processed KB pattern detection (`kb:patterns`) and update generation (`kb:update`) syncing knowledge store entries in `.kb-updates.json`.

- **M2M Service-Key Rotation Operations**: Added persistent dashboard-owned
  service-key rotation/rollback deployment wiring, fail-closed Prometheus
  scrape authentication, bounded rotation and registry alerts, and operator
  runbooks for issue #1161.
- **Control-Plane Boundary & Deployment Promotion Model**: Defined the three-tier boundary between repo CI, release orchestration, and deployment promotion. Added `docs/DEPLOYMENT_PROMOTION_MODEL.md` with environment promotion ladder, gating rules, and cross-repo coordination patterns.
- **Cross-Repo Deployment Schemas**: Added `schemas/deployment-manifest.schema.json` and `schemas/verification-result.schema.json` as standardized artifacts for cross-repo deployment metadata and promotion gating (per #966, #975).
- **BitVMX High-Efficiency Computation (G-44)**: Transitioned to Active Scaffolding with foundational state machine and adaptive challenge logic.
- **Expanded Phase 7 Research (v1.9.4)**: Added BIP-119, BIP-324, ZKCP, and decentralized transport research anchors.
- **Expanded Bitcoin Stack Research**: Added deep dives for FROST (G-14), OP_CAT (G-15), and Fedimint (G-16) to FULL_STACK_BITCOIN_RESEARCH.md.
- **BIP-353 DNS Payment Implementation**: Initialized foundational bridge and resolution logic for human-readable Bitcoin addresses (G-12).
- **Strategic Scoring Update**: Updated SCORING_MATRIX.md and GAPS.md with scores and implementation paths for Phase 7 candidates.
- **CI/CD Hardening**: Unified `test:phase7` script in admin-dashboard for targeted verification.

### Fixed
- **Org Security Script Non-Interactive Resilience**: Enhanced `scripts/verify_org_security.py` to output a standard skip message (`[SKIP]`) and exit cleanly with status code 0 when `GITHUB_TOKEN` is not provided in local or offline CI environments.
- **Organization Readiness Verification Resilience**: Enhanced `scripts/verify_org_readiness.py` to handle environments without `gh` CLI or active GitHub authentication gracefully by outputting informational skip notices instead of process failure exceptions.
- **CHANGELOG Hygiene**: Removed duplicate `[0.2.5]` section and merged duplicate `[Unreleased]` entries.
- **Repository Maintenance & Hygiene**: Hardened root `.gitignore` with environment files and common build artifacts. Remediated workspace drift by removing redundant lockfiles and workspace manifests from service subdirectories. Enhanced `system_audit.py` to enforce workspace hygiene and updated service Dockerfiles to align with the single-lockfile monorepo structure.

## [0.2.5] - 2026-06-15

### Added
- **SIDL Hardening**: Implemented mandatory API key authentication for state-changing SIDL endpoints (CON-353).
- **Full Bitcoin Stack Research**: Published 'docs/architecture/FULL_STACK_BITCOIN_RESEARCH.md' covering RGB, BitVM, and FDC3.
- **Architectural Clarity**: Added 'CONTROL_ASSURANCE_MAPPING.md' and updated 'ARCHITECTURE_MODEL.md'.

### Fixed
- **Workflow Realignment**: Corrected repository paths in 'multi-env-test.yml' and 'synergy-test.yml' to reflect monorepo pivot.
- **Render Remediation**: Updated blueprint API with correct build/start commands for UI and Labs Site (CON-739).
- **Docker Compose**: Standardized 'docker-compose.yml' to orchestrate external service stubs and hardened internal services.
- **CI Resilience**: Standardized all workflows to 'self-hosted' runners and added 'paths-ignore' for documentation.

## [0.2.4] - 2026-06-13

### Added
- **CI Path Optimization**: Added `paths-ignore` to all GitHub Workflows to prevent documentation-only changes from triggering heavy CI suites.
- **Repository De-cluttering**: Archived over 50 legacy maintenance and reconstruction scripts to `docs/archived-scripts/`.
- **Phase 7 BFF Topology Scaffolding**: Initial decomposition of the Gateway into UI-BFF, Wallet-BFF, and Sovereign-Proxy within the Admin Dashboard.
- **Unified Cross-Chain Balance API**: A single entry point for consolidated liquidity visibility across Bitcoin L1, L2 (Lightning/RGB), and Stacks (sBTC).
- **Nostr P&L Telemetry**: Implemented decentralized institutional P&L reporting using Nostr Event Kind 20626.
- **Hardened ZSE Audit**: Added `hardened_audit.py` with aggressive Zero Secret Egress (ZSE) scanning for RSA keys and cloud provider tokens.
- **RGB Stack Upgrade**: Upgraded core protocol stack to version 0.12.0 for improved scalability and security.
- **Execution Simulation**: Pre-execution cost and policy validation for institutional settlement.
- **Deterministic BOS Supply Chain**: Commitment window and manifest generation logic for immutable verification.
- **Institutional Treasury Enhancements**: Integrated Glassnode API for real-time Profit Ratio and Unrealized PnL metrics.
- **Multi-Sig Intent Drafting**: Implemented Safe{Core} compatible treasury intent drafting for autonomous rebalancing with human-in-the-loop approval.
- **BOS Invoicing**: Integrated Request Network for decentralized business-to-business invoicing and payment tracking.
- **Sovereign Handshake v2**: Enhanced handshake logic for multi-sig execution of agent-drafted financial maneuvers.

### Improved
- **Documentation Alignment**: Moved root-level strategic and architecture documents to `docs/architecture/` and updated all internal references.
- **README Visibility**: Added CI status badges to `README.md` for real-time hygiene and security visibility.
- **System Drift Remediation**: Restored critical missing Phase 6 logic in the Gateway Engine and UI.
- **UI Restoration**: Rebuilt and integrated 7 missing Phase 6 dashboard components in `conxian-ui`.
- **Gateway Engine**: Injected missing logic for AI Allocation, UBI Identity, Nexus State, and ALEX Method B.
- **CI Hygiene**: Implemented `hygiene-drift-guard.yml` to prevent future implementation drift and ensure 100% audit alignment.
- **System Audit Modernization**: Refactored `system_audit.py` to align with the post-submodule monorepo topology and active service monitoring.
- **Service Governance Standardization**: Enforced mandatory `LICENSE` and `SECURITY.md` files across all active services (`admin-dashboard`, `admin-pulse-bos`, `elizaos-plugin-conxian`).
- **Package Metadata Hygiene**: Initialized standardized `package.json` for `admin-pulse-bos`.

## [0.2.3-aligned] - 2026-06-08

### Added
- **CI Path Optimization**: Added `paths-ignore` to all GitHub Workflows to prevent documentation-only changes from triggering heavy CI suites.
- **Repository De-cluttering**: Archived over 50 legacy maintenance and reconstruction scripts to `docs/archived-scripts/`.
- **Multidimensional Platform Pulse**: Launched at `/multidimensional`, integrating Bitcoin-native business intelligence.
- **Sovereign Financial Office (SFO) Integration**: Embedded the SFO Command Pulse from `admin-pulse-bos` into the platform dashboard.
- **UI-BFF Telemetry API**: Implemented `/api/v1/ui/telemetry` for real-time service health monitoring, replacing static stubs.
- **BFF Scaffolding**: Deployed skeleton endpoints for Unified Liquidity, Nostr P&L, and Wallet PSBT coordination.
- **Admin Navigation Enhancement**: Unified the platform interface with direct access to Multidimensional metrics and SFO controls.

### Fixed
- **Navigation Drift**: Resolved issue where the Multidimensional dashboard was unreachable via the main UI.
- **Component Interactivity**: Added missing refresh triggers and state management to the Pulse dashboard.
- **Error Handling**: Hardened `BlueprintCard` and `SettingsPage` against fetch failures and unauthorized access.

## [0.2.2-aligned] - 2026-05-20
### Fixed
- **System Drift Remediation**: Restored massive missing Phase 6 logic in the Gateway office and UI.
- **Gateway Engine**: Rebuilt `engine/mod.rs` and `api/mod.rs` to support AI Allocation, UBI Identity, Nexus State, and Nostr Telemetry.

## [0.2.1] - 2026-04-10

### Added
- **CI Path Optimization**: Added `paths-ignore` to all GitHub Workflows to prevent documentation-only changes from triggering heavy CI suites.
- **Repository De-cluttering**: Archived over 50 legacy maintenance and reconstruction scripts to `docs/archived-scripts/`.
- **Execution Simulation**: Pre-execution cost and policy validation for institutional settlement.
- **Deterministic BOS Supply Chain**: Commitment window and manifest generation logic for immutable verification.
- **ALEX Readiness (Method B)**: Direct contract-call transaction construction for sovereign custody and enclave-backed signing.
- **Structured Finance**: Implemented Ops Loans with Junior/Senior tranches and Guardian intent verification.
- **Offline-First POS**: TEE-cached transaction queue and local mesh gossip (Bluetooth/WiFi) for load-shedding resilience.
- **Universal Bitcoin Identity (UBI)**: DID-linked sovereign identity management via RGB/Taproot and BitVM proofs.
- **Nexus Glass Node State**: Full state synchronization and Merkle root management for L1/L2 parity.
- **Enterprise Connectors**: Native OData/ERP translation layers and ISO 20022 bridging (pacs.008, pacs.009).

### Improved
- **Documentation Alignment**: Moved root-level strategic and architecture documents to `docs/architecture/` and updated all internal references.
- **README Visibility**: Added CI status badges to `README.md` for real-time hygiene and security visibility.
- **Phase 6 UI Components**: Launched `AiAllocationCard`, `NexusSyncStatus`, `UbiIdentityCard`, and `AlexMethodB` in `conxian-ui`.
- **Core API Client**: Standardized all Gateway proprietary endpoints with strict typing and resilient skeleton loaders.

## [0.2.0] - 2025-10-15

### Added
- **CI Path Optimization**: Added `paths-ignore` to all GitHub Workflows to prevent documentation-only changes from triggering heavy CI suites.
- **Repository De-cluttering**: Archived over 50 legacy maintenance and reconstruction scripts to `docs/archived-scripts/`.
- **Execution Simulation**: Pre-execution cost and policy validation for institutional settlement.
- **Deterministic BOS Supply Chain**: Commitment window and manifest generation logic for immutable verification.
- **Global Liquidity Mesh**: HTLC-based atomic swap orchestration across Stacks, Liquid, and Rootstock.
- **Decentralized Risk Oracle**: Cryptographically signed Risk Proofs and assessments for all layers.
- **Kwil Transactional State**: Migrated Nexus Glass Node state and history storage to Kwil.
- **Sovereign AI Allocation**: Real-time compute weighting and risk-optimized asset management.
- **Hardware Security**: Integrated HSM FIPS 140-2 Level 3 status tracking.

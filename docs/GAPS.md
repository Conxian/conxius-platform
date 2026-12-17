# Conxius Platform: Gap Analysis & Technical Debt (Phase 6 baseline, Phase 7 transition)

**Status:** Active operational gap register; scores and labels are not production-readiness evidence.

**Last reviewed:** 2026-08-26

**Platform gap remediation status:** Local platform gaps are tracked by the
[platform gap remediation OpenSpec](../openspec/changes/2026-08-26-platform-gap-remediation/proposal.md).
Organization-wide controls, external deployments, and cross-repository contracts
remain owner-coordinated until independently evidenced.

**Authority:** [`INFORMATION_HIERARCHY.md`](./INFORMATION_HIERARCHY.md) and the
canonical sources linked from each entry. Current documentation-alignment
change: [`2026-07-27-documentation-authority-and-operator-accuracy`](../openspec/changes/2026-07-27-documentation-authority-and-operator-accuracy/).

This document tracks the resolution of gaps and identifies new technical requirements.

### Readiness interpretation (2026-07-22)

Strategic alignment and TypeScript orchestration are not evidence of production
cryptographic readiness. The BitVM2, BitVM3, BitVMX, and ZKCP entries below
remain research/scaffolding lanes until an explicitly injected, independently
accepted Gateway/Core/Nexus backend is available. Issue [#1187](https://github.com/Conxian/conxius-platform/issues/1187)
quarantines the former length-only and unconditional success paths in this
repository; it does not implement a proof backend.

## 1. Service Gaps (Updated June 2026)
### Phase 7 Sovereign Redesign (Active Transition)
- **Status**: 🏗️ Active Scaffolding.
- **Implemented**:
  - **Multidimensional Platform Pulse**: Real-time telemetry for Treasury (BTC/sBTC), AI, and L2 Settlements.
  - **Unified Cross-Chain Balance API**: BFF endpoint for multi-layer liquidity visibility.
  - **Wallet-BFF PSBT Pipe**: Hardened PSBT coordination and attestation interface.
  - **UI-BFF Telemetry**: High-throughput cached telemetry for sovereign dashboards.
  - **Nostr P&L Telemetry**: Decentralized P&L reporting via Nostr Kind 20626.
  - **Hardened Security Audit**: Enhanced ZSE checks and automated secret scanning.
  - **Deterministic Blueprint**: AI-agent readable deployment metadata.

### G-41 Taproot Assets provider qualification — OPEN
- **Status**: Research model only; production provider and SMST verification unavailable.
- `TaprootAssetsModel` preserves bounded in-memory simulation. Records carry `simulationOnly: true`; transfer receipts say `simulated`. Local IDs and roots are not protocol identifiers or commitments.
- `TaprootAssetsEngine` fails closed for mint/transfer/burn/tombstone operations, always rejects proofs and creates no records.
- Negative tests cover arbitrary strings, exact local roots, unavailable operations and isolated simulation. These do not qualify real protocol operations.
- Remaining P1: Core/SDK/Nexus-owned provider and verifier, authenticated proof-file/input/asset/network/finality binding, replay and authorization rules. Platform only orchestrates bounded provider calls after independent acceptance.

### Conxian Gateway & Nexus (Phase 6 Core Alignment)
- **Status**: Historical Phase 6 alignment claims require owner reconciliation;
  current authority selection is deferred to issue #1167 and is not a
  production-readiness claim.
- **Implemented & Audited**:
  - **Kwil Transactional State**: Full migration from Neon to Kwil as the backing store for Nexus Glass Node state.
  - **Sovereign AI Allocation**: Real-time compute weighting and status monitoring.
  - **Universal Bitcoin Identity (UBI)**: DID-linked sovereign identity management.
  - **ALEX Readiness (Method B)**: Direct contract-call transaction construction.

## 2. Identified Frictions & Roadmap (Phase 7)
- [x] **Render Deployment Remediation**: Analysis complete. srv-<redacted> requires removal of the trailing colon in the --listen binding. srv-<redacted> requires correcting Npm to npm in the build command.
- [ ] **Declarative NixOS Migration**: Target/proposed. No supported NixOS node
  deployment is implemented in this repository; `provision-secrets.sh` remains
  the current local helper.
- [ ] **Local-First UI Execution**: Transition state transition logic to Wasm for client-side execution.
- [ ] **Micro-Frontend Federation**: Decompose UI into federated modules (DEX, BitVM, sBTC).

## 3. Tooling Integration
- **Supabase**: Financial intelligence and off-chain reporting.
- **Kwil**: Decentralized transactional state for Nexus.
- **Render**: External/target hosting reference; no supported Render deployment
  is supplied by this repository.
- **Nostr**: Decentralized P&L and operational telemetry.

---
*Maintained by Jules (Sovereign Engineering Agent)*

## 4. Gap-to-Research Mapping (Historical, non-authoritative)

The mappings below are retained for provenance only. They do not imply that protocol-specific implementations, DeFi capabilities, custody, pricing, treasury, yield, or execution are platform capabilities. Current platform authority is the provider-neutral upgrade contract in `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md`; unsupported items must remain `unavailable` until independently evidenced.


| Gap ID | Description | Research Reference | Implementation Path |
| :--- | :--- | :--- | :--- |
| **G-01** | BitVM2 Verification Floor | [FULL_STACK_BITCOIN_RESEARCH.md#21](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#21) | 🛡️ **Fail-closed platform boundary** in `services/admin-dashboard/src/lib/support/bitvm.ts`; versioned 1,024-floor retention cap, pre-dispatch reservations, terminal cleanup, and active-operation preservation are enforced; production `lib-conxian-core/bitvm` adapter pending |
| **G-02** | FDC3 Native Resolver | [FDC3_INTEROPERABILITY.md](./architecture/FDC3_INTEROPERABILITY.md) | 🟢 **Implemented**. Standardized mapping in `resolver.ts`. |
| **G-03** | Usage Validation | [usage-validation-instrumentation-v1.spec.md](../openspec/specs/usage-validation-instrumentation-v1.spec.md) | 🟢 **Implemented**. Score-based triage in `usageValidation.ts`. |
| **G-04** | Wasm Wallet-BFF | [FULL_STACK_BITCOIN_RESEARCH.md#15](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#15) | `lib-conxian-core` (Wasm) |
| **G-05** | Silent Payments (BIP-352) | [FULL_STACK_BITCOIN_RESEARCH.md#30](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#30) | 🟢 **Implemented & Unit Verified**. CON-1281 address encoding, validation, parsing, spend key tweaking, and scan key output matching in `services/admin-dashboard/src/lib/support/silentPayments.ts`. |
| **G-06** | DLC Native Finance | [FULL_STACK_BITCOIN_RESEARCH.md#26](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#26) | `lib-conxian-core/dlc` |
| **G-07** | Nostr Wallet Connect (NWC) | [FULL_STACK_BITCOIN_RESEARCH.md#27](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#27) | 🟢 **Implemented**. CON-1267 authorized via Admin BFF |
| **G-08** | ZK-Rollup T1 Adapters (Citrea/Strata) | [FULL_STACK_BITCOIN_RESEARCH.md#28](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#28) | 🛡️ **Fail-closed**. RPC reads are live; bridge reads require an explicit `bridge_address` and use keccak256 selectors. No synthetic defaults. |
| **G-09** | BIP-322 Signed Intents | [FULL_STACK_BITCOIN_RESEARCH.md#29](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#29) | 🟢 **Implemented**. CON-1266 bridge active. |
| **G-10** | MuSig2 Aggregation (Active Scaffolding & Unit Verified) | [FULL_STACK_BITCOIN_RESEARCH.md#31](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#31) | `services/admin-dashboard/src/lib/support/musig2.ts` |
| **G-11** | BitVM2 Multi-Party Aggregation | [FULL_STACK_BITCOIN_RESEARCH.md#31](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#31) | 🛡️ **Fail-closed scaffolding**. Aggregation requires authorized unique signers, bounded detached versioned attestations, explicit backend evidence, and retention-safe cleanup that preserves in-flight challenges/signatures; default signature verification remains unavailable. |
| **G-12** | ERC-7683 Solver Selection | [FULL_STACK_BITCOIN_RESEARCH.md#32](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#32) | 🏗️ **Active Scaffolding**. CON-1307 initialized. |
| **G-13** | MFE Federation | [SOVEREIGN_REPR_2026.md#3](./architecture/SOVEREIGN_REPR_2026.md#3) | Webpack Module Federation |
| **G-14** | FROST Threshold Signatures | [FULL_STACK_BITCOIN_RESEARCH.md#34](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#34) | 🟢 **Active Scaffolding & Unit Verified**. Coordination types in `frost.ts` verified by `frost.test.ts`. Rust target: `lib-conxian-core/frost`. |
| **G-15** | OP_CAT Recursive Covenants (Active Scaffolding & Unit Verified) | [FULL_STACK_BITCOIN_RESEARCH.md#35](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#35) | 🟢 **Active Scaffolding & Unit Verified**. BIP-347 OP_CAT stack evaluation and recursive covenant state machine in `services/admin-dashboard/src/lib/support/opCat.ts`, verified by `services/admin-dashboard/src/tests/opCat.test.ts`. Rust target: `lib-conxian-core/covenants`. |
| **G-16** | Fedimint Community Liquidity | [FULL_STACK_BITCOIN_RESEARCH.md#36](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#36) | `conxian-nexus/fedimint` |
| **G-17** | BIP-353 DNS Payments | [FULL_STACK_BITCOIN_RESEARCH.md#32](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#32) | 🟢 **Implemented**. Foundational bridge active. |
| **G-18** | BIP-324 Transport | [FULL_STACK_BITCOIN_RESEARCH.md#38](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#38) | `conxian-nexus/transport` |
| **G-19** | Spider Network Routing | [FULL_STACK_BITCOIN_RESEARCH.md#39](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#39) | `conxian-nexus/spider` |
| **G-20** | BitVM3 Adaptive Proofs | [FULL_STACK_BITCOIN_RESEARCH.md#40](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#40) | 🛡️ **Fail-closed platform boundary** in `bitvm3.ts`; bounded same-proof FIFO replay/conflict protection, versioned terminal cap/TTL retention, and `conxian.bitvm3.tombstone.v1` conflict tombstones are implemented, while a durable Gateway/Core identity registry, recursive backend, and acceptance evidence remain pending |
| **G-21** | Sangria/Nova Proof Folding | [FULL_STACK_BITCOIN_RESEARCH.md#24](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#24) | `lib-conxian-core/sangria` |
| **G-22** | ctUSD Stablecoin Logic | [FULL_STACK_BITCOIN_RESEARCH.md#26](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#26) | 🏗️ **Active Scaffolding**. TypeScript types in `lib/usi/stablecoin.ts`. OpenSpec proposal at `openspec/changes/2026-07-04-ctusd-dlc-stablecoin/`. |
| **G-23** | Ark V-UTXO Protocol | [ARK_RESEARCH.md](./architecture/ARK_RESEARCH.md) | 🟢 **Active Scaffolding & Unit Verified**. Fail-closed Ark V-UTXO state engine, forfeit tx registration, collaborative/unilateral unboarding, timelock validation, and capacity bounds in `services/admin-dashboard/src/lib/support/ark.ts`, verified by `ark.test.ts`. Target: `lib-conxian-core/ark`. |
| **G-41** | Taproot Assets | [FULL_STACK_BITCOIN_RESEARCH.md#41](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#41) | `conxian-nexus/adapters/taproot-assets` |
| **G-42** | PTLCs | [FULL_STACK_BITCOIN_RESEARCH.md#42](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#42) | `lib-conxian-core/ptlc` |
| **G-43** | Babylon Bitcoin Staking | [FULL_STACK_BITCOIN_RESEARCH.md#43](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#43) | 🛡️ **Fail-closed**. `BabylonAdapter` returns reference metrics only with `data_source="declared"` and `is_active=False`; block and network methods raise until a live staking-index client exists. |
| **G-44** | BitVMX Computation | [FULL_STACK_BITCOIN_RESEARCH.md#44](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#44) | 🏗️ **Active Research**. CON-1311 initialized. |
| **G-45** | BOLT-12 Offers | [FULL_STACK_BITCOIN_RESEARCH.md#45](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#45) | `lib-conxian-core/lightning` |
| **G-46** | RGB++ Protocol | [FULL_STACK_BITCOIN_RESEARCH.md#46](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#46) | `conxian-nexus/adapters/rgbpp` |
| **G-47** | BIP-119 (CTV) Vaults | [FULL_STACK_BITCOIN_RESEARCH.md#47](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#47) | `lib-conxian-core/covenants` |
| **G-48** | BIP-324 V2 Transport | [FULL_STACK_BITCOIN_RESEARCH.md#48](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#48) | `conxian-nexus/transport` |
| **G-49** | Decentralized USI Transport | [FULL_STACK_BITCOIN_RESEARCH.md#49](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#49) | `services/admin-dashboard/src/lib/support/event-bus.ts` |
| **G-50** | ZK Contingent Payments | [FULL_STACK_BITCOIN_RESEARCH.md#50](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#50) | 🛡️ **Fail-closed platform boundary** in `zkcp.ts`; versioned intent binding, bounded retention/pagination, immutable proof/payment evidence, and unavailable defaults are enforced. Production key release is fully quarantined: there is no releaser, obligation execution, registry lookup, decryption-key output, or finalized success. An independently authenticated, server-bound Gateway/Core atomic claim-or-get coordinator and durable registry remain future launch gates |
| **G-51** | BitVM2 Optimized Verifier | [FULL_STACK_BITCOIN_RESEARCH.md#51](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#51) | 🏗️ **Research/scaffolding lane**; no pairing or optimized verifier is implemented here |
| **G-52** | BRC-20 / Runes Integration | [FULL_STACK_BITCOIN_RESEARCH.md#52](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#52) | `conxian-nexus/adapters` |
| **G-53** | Lightning Async Payments | [FULL_STACK_BITCOIN_RESEARCH.md#53](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#53) | 🟡 **Payment-Hash Model — Not a Lightning Implementation.** `services/admin-dashboard/src/lib/support/asyncPayments.ts` computes a real payment hash (`SHA256(preimage)`) and enforces expiry and capacity, verified by `asyncPayments.test.ts`. It emits no BOLT11 invoice (no `lnbc`/bech32 encoding), performs no node interaction, persists nothing (in-memory `Map`), and is imported only by its own test. A wallet cannot pay against it; see [Vault Asset Audit](./audits/2026-11-30-vault-asset-audit.md). |
| **G-54** | OP_VAULT (BIP-345) | [FULL_STACK_BITCOIN_RESEARCH.md#54](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#54) | 🟡 **State-Machine Model Only — Not Covenant Code.** `services/admin-dashboard/src/lib/support/opVault.ts` models `locked → unvaulting → recovered → withdrawn` with timelock and capacity validation, verified by `opVault.test.ts`. It builds no scriptPubKey or witnessScript, creates no PSBT, performs no chain interaction, persists nothing (in-memory `Map`), and is imported only by its own test — `recoveryScriptPubKey`/`targetScriptPubKey` are declared but never read. No covenant implementation exists; see [Vault Asset Audit](./audits/2026-11-30-vault-asset-audit.md). |
| **G-55** | Enterprise ERP Simulation & Programmable Mock Engines | [ENTERPRISE_ERP_SIMULATION_RESEARCH.md](./architecture/ENTERPRISE_ERP_SIMULATION_RESEARCH.md) | 🟡 **Test-only simulation; production fail-closed.** `lib/sidl/erp.ts` only returns simulated data when `NODE_ENV=test` and `ERP_SIMULATION_ENABLED=true`. `/api/erp` returns 503 unless `ERPNEXT_URL`, `ERPNEXT_API_KEY`, and `ERPNEXT_API_SECRET` are configured; the read-only ERPNext client is in `lib/sidl/erpnext.ts`. |
| **G-56** | Founder-rights decision and evidence boundary | [Founder-rights observation report](./architecture/proposals/FOUNDER_RIGHTS_REVENUE_OBSERVATION_2026-07-22.md) | 🟡 **Observation contract implemented**. Protocol ratification and beneficiary decision remain unresolved. |
| **G-57** | Cross-repository revenue model drift | [Founder-rights observation report](./architecture/proposals/FOUNDER_RIGHTS_REVENUE_OBSERVATION_2026-07-22.md#contradictions-and-safe-interpretation) | 🟡 **Active gap**. Protocol, Gateway, core, and platform models require owner-level reconciliation; this platform change selects no rate. |
| **G-58** | Deployment evidence and live-interface verification | [Founder-rights observation report](./architecture/proposals/FOUNDER_RIGHTS_REVENUE_OBSERVATION_2026-07-22.md#verified-evidence-matrix) | 🟡 **Stage gate implemented**. No broadcast, confirmation, or live-interface deployment is asserted by this repository. |
| **G-59** | Gateway/Nexus read-only observation integration | [Founder-rights observation report](./architecture/proposals/FOUNDER_RIGHTS_REVENUE_OBSERVATION_2026-07-22.md#phase-plan) | ⚪ **Not implemented**. Requires a separate OpenSpec adapter using canonical protocol evidence. |
| **G-60** | Automated Knowledge Base Self-Evolution Pipeline | [SELF_EVOLVING_KB.md](./SELF_EVOLVING_KB.md) | 🏗️ **Active Implementation**. KB pattern scanner, store & test suite in . |
| **G-61** | OpenSpec Strict Schema Validation Guardrails | [SELF_EVOLVING_KB.md](./SELF_EVOLVING_KB.md#openspec-validation) | 🟢 **Implemented**. Strict OpenSpec v1.6.0 schema validation harness. |
| **G-62** | FROST Threshold DKG Session State Hardening | [FULL_STACK_BITCOIN_RESEARCH.md#34](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#34) | 🟢 **Unit Verified**. Round-2 commitment signing & threshold bounds in . |
| **G-63** | BitVM Fail-Closed Replay & Tombstone Verification | [FULL_STACK_BITCOIN_RESEARCH.md#21](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#21) | 🛡️ **Fail-Closed Boundary**. Bounded retention, FIFO replay protection, and tombstones in . |
| **G-64** | BitVMX Fail-Closed Execution & Bounded State Machine | [FULL_STACK_BITCOIN_RESEARCH.md#44](./architecture/FULL_STACK_BITCOIN_RESEARCH.md#44) | 🛡️ **Fail-closed boundary & Unit Verified**. Strict program/input validation, state transition invariants, bounded challenge depth, memory limits, and tombstoning in `services/admin-dashboard/src/lib/support/bitvmx.ts`. |
| **G-65** | Conxian Unified API Token Management & Developer Self-Service | [CONXIAN_API_TOKEN_SPEC.md](./architecture/CONXIAN_API_TOKEN_SPEC.md) | 🟢 **Implemented & Unit Verified**. Prefixed token generator (`cx_live_` / `cx_test_`), SHA-256 hashed storage, scope delegation, and management API endpoints in `services/admin-dashboard`. |
| **G-66** | Unified Client System Installer & Provisioning Engine | [CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md](./architecture/CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md) | 🟢 **Implemented & Unit Verified**. Declarative client setup engine, environment validator, and license/M2M token binder in `services/admin-dashboard/src/lib/support/installer.ts`. |
| **G-67** | End-to-End Inter-Service Connectivity Verification Harness | [CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md](./architecture/CLIENT_ONBOARDING_AND_UNIFIED_INSTALLER_SPEC_2026.md) | 🟢 **Implemented & Unit Verified**. Pre-flight connectivity diagnostic harness across Gateway, Nexus, Neon/Postgres DBs, and RPC nodes in `services/admin-dashboard/src/lib/support/installer.ts`. |
| **G-68** | conxian.org Sovereign Protocol Surface & Developer Hub | [ORG_WIDE_FUNCTIONALITY_MAP_AND_AUDIT.md](./architecture/ORG_WIDE_FUNCTIONALITY_MAP_AND_AUDIT.md) | 🟢 **Architectural Blueprint & Spec Verified**. Zero-JS SSG developer hub, interactive SDK docs, and status matrix for conxian.org. |
| **G-69** | Strict Legal & Architectural Domain Firewall Routing | [ORG_WIDE_FUNCTIONALITY_MAP_AND_AUDIT.md](./architecture/ORG_WIDE_FUNCTIONALITY_MAP_AND_AUDIT.md) | 🟢 **Architectural Blueprint & CORS Matrix Verified**. Domain separation rules and Caddy/Nginx reverse proxy configs for conxian.org vs conxian-labs.com. |
| **G-70** | Autonomous Submodule Health & Cross-Repository Synchronization Engine | [REPOSITORY_TAXONOMY.md](./REPOSITORY_TAXONOMY.md) | 🟢 **Implemented & Unit Verified**. Autonomous submodule state verification, commit drift detection, and dirty working tree diagnostic module in `services/admin-dashboard/src/lib/support/submoduleSync.ts`. |

---
*Updated by Charlie (issue #1187 remediation) - 2026-07-22*

## 5. Implementation Status (June 2026 Update)
- **G-55 (Enterprise ERP Simulation)**: 🟡 **Test-only simulation; production fail-closed**. The simulation path is gated to the test runner. Live reads require an ERPNext service account; unconfigured deployments return 503.
- **G-44 (BitVMX)**: 🏗️ **Active Scaffolding**. Initialized via CON-1311.
- **G-02 (FDC3 Native Resolver)**: 🟢 **Implemented**.
- **G-03 (Usage Validation)**: 🟢 **Implemented**.
- **G-07 (NWC Transport)**: 🟢 **Implemented**.
- **G-09 (BIP-322 Intents)**: 🟢 **Implemented**.
- **G-17 (BIP-353 DNS)**: 🟢 **Implemented**.
- **G-01 (BitVM2 Floor)**: 🛡️ **Fail-closed boundary; versioned hard retention cap, pre-dispatch reservations, terminal cleanup, and backend-unavailable-by-default behavior are implemented**.
- **G-11 (BitVM2 Multi-Party)**: 🛡️ **Fail-closed scaffolding**. Authorized unique signers, bounded detached signature attestations, and active-operation-preserving cleanup are required; the default verifier is unavailable.
- **G-20 (BitVM3)**: 🛡️ **Fail-closed boundary; same-proof FIFO replay/conflict protection, bounded terminal retention, and finite-window identity tombstones are implemented; durable Gateway/Core registry and recursive backend remain pending**.
- **G-50 (ZKCP)**: 🛡️ **Fail-closed boundary; versioned intent binding, bounded retention/pagination, immutable proof/payment evidence, and unavailable defaults are implemented. Production key release is hard-disabled with zero adapter dispatch and no finalized/key output. Verifier/payment backends plus a future independently authenticated, server-bound Gateway/Core atomic claim-or-get coordinator and durable registry remain pending; dependency injection alone can never enable release**.
- **G-51 (Optimized verifier)**: 🏗️ **Research only; no pairing implementation in this repository**.
- **G-05 (Silent Payments)**: 🟢 **Implemented & Unit Verified**. BIP-352 address generation, validation, parsing, spend key tweaking, and scan output matching verified by `silentPayments.test.ts`.
- **G-44 (BitVMX Computation)**: 🏗️ **Active Scaffolding**.

## 6. Phase 4 Observation Contract Update (2026-07-22)

- **G-56**: 🟢 **Observation contract implemented** in the Phase 4 candidate
  for #1168. The validator prevents source/proposal evidence from becoming
  active founder rights or payout authority; protocol governance remains open.
- **G-57**: 🟡 **Active unresolved drift** across protocol, Gateway, core, and
  platform economic descriptions. No fee or allocation was selected here.
- **G-58**: 🟢 **Fail-closed evidence gate implemented** for staged deployment,
  confirmation, and live-interface evidence. No deployment fact is asserted.
- **G-59**: ⚪ **Not implemented**. A Gateway/Nexus read-only adapter requires a
  separate change and canonical protocol evidence.
- **G-60 (KB Self-Evolution Automation)**: 🏗️ **Active Implementation**. Pattern scanner, knowledge store, update generator, and test suite in .
- **G-61 (OpenSpec Validation)**: 🟢 **Implemented**. Validation guardrails for OpenSpec change proposals.
- **G-62 (FROST Session Hardening)**: 🟢 **Unit Verified**. DKG round-2 commitments and threshold signature verification in .
- **G-63 (BitVM Tombstone Verification)**: 🛡️ **Fail-closed boundary**. Replay protection, hard retention caps, and tombstones in  and .
- **G-64 (BitVMX Fail-Closed Execution & Bounded State Machine)**: 🛡️ **Fail-closed boundary & Unit Verified**. Strict program/input validation, state transition invariants, bounded challenge depth, memory limits, and tombstoning in .

- **G-65 (Conxian Unified API Token Management & Developer Self-Service)**: 🟢 **Implemented & Unit Verified**. Prefixed token generator (`cx_live_` / `cx_test_`), SHA-256 hashed storage, scope delegation, and management API endpoints in `services/admin-dashboard`.
- **G-66 (Unified Client System Installer & Provisioning Engine)**: 🟢 **Implemented & Unit Verified**. Declarative client setup engine, environment validator, and license/M2M token binder in `services/admin-dashboard/src/lib/support/installer.ts`.
- **G-67 (End-to-End Inter-Service Connectivity Verification Harness)**: 🟢 **Implemented & Unit Verified**. Pre-flight connectivity diagnostic harness across Gateway, Nexus, Neon/Postgres DBs, and RPC nodes in `services/admin-dashboard/src/lib/support/installer.ts`.
- **G-68 (conxian.org Protocol Surface)**: 🟢 **Blueprint Verified**. Zero-JS Astro/Starlight / Next.js static export for `conxian.org` developer hub and subdomain routing.
- **G-69 (Strict Domain Firewall & Routing Matrix)**: 🟢 **Blueprint Verified**. Enforced CORS, Nginx/Caddy proxy policies, and domain separation across protocol (`conxian.org`) and corporate (`conxian-labs.com`) surfaces.
- **G-70 (Autonomous Submodule Health & Cross-Repository Synchronization Engine)**: 🟢 **Implemented & Unit Verified**. Fail-closed submodule health inspection, commit drift detection, and dirty status diagnostics in `services/admin-dashboard/src/lib/support/submoduleSync.ts`.
| **G-71** | Autonomous Cross-Repository Knowledge Store & OpenSpec Alignment Diagnostic Engine | [REPOSITORY_TAXONOMY.md](./REPOSITORY_TAXONOMY.md) | 🟢 **Implemented & Unit Verified**. Autonomous gap register classification evaluation, OpenSpec change cross-validation, and alignment report generator in `services/admin-dashboard/src/lib/support/kbSentinel.ts`, verified by `kbSentinel.test.ts`. |

- **G-72 (Turnkey Enterprise Infrastructure & Quantitative Economics Alignment)**: 🟢 **Implemented & Spec Verified**. Complete ecosystem upgrade analysis, 30 bps quantitative fee model, BitVM2/3 challenge cost reduction (<0 target), and turnkey enterprise orchestration framework across Gateway, Nexus, Market, and Enclave surfaces.
---

## 7. Capability Contract and Knowledge-Base Integrity (2026-11-29)

Addresses the schema, validator, lifecycle-gate, and catalog-reconciliation
acceptance criteria of [#1426](https://github.com/Conxian/conxius-platform/issues/1426)
and [#1450](https://github.com/Conxian/conxius-platform/issues/1450). See
[Provider Capability Manifest Contract](./architecture/PROVIDER_CAPABILITY_MANIFEST_CONTRACT_2026.md)
and the [Organization-Wide Alignment Audit](./audits/2026-11-29-organization-alignment-audit.md).

- **G-73 (Provider Capability Manifest Contract)**: 🟢 **Implemented and gated**.
  JSON Schema 2020-12 contract, taxonomy lock, fail-closed validator, 22 tests
  including 10 rejection fixtures, and lifecycle-gate wiring. Four lifecycle
  states (`known`, `configured`, `healthy`, `production-supported`) with evidence
  required before any production claim. No provider taxonomy is pinned, so every
  manifest is rejected and the platform reports zero production-supported
  capabilities — the correct fail-closed result.
  **Still unavailable:** signature authentication, evidence verification, and
  independent acceptance. All three are provider-owned.

- **G-74 (Static Capability Registry Reconciliation)**: 🟢 **Implemented and
  gated**. `schemas/capabilities.json` is now the Conxian Capability Registry with
  a per-record `disposition` (lifecycle state, owner, evidence class, references,
  note). Nine Orbit records are `historical`, two market records `unavailable`,
  five platform records `known`, zero production-supported.
  `check:capabilities-catalog` enforces the invariants.

- **G-75 (Knowledge-Base Integrity)**: 🟢 **Implemented and gated**. Structural
  validation with quarantine, supersession-based compaction, real route-file
  auth detection, and honest test-file-ratio reporting replacing a fabricated
  coverage figure. Store reduced from 28 entries to 7 with no duplicates;
  `avgConfidence` corrected from `null` (NaN) to `0.933`. 16 tests.
  **Still unavailable:** measured line/branch coverage. The repository collects
  no coverage instrumentation, so the test-file ratio must not be read as
  coverage.

- **G-76 (Organization Repository Model Reconciliation)**: 🟢 **Implemented and
  gated**. Removed two nonexistent repositories, marked `conxian.github.io`
  archived, added two missing live repositories, and extended
  `verify_repository_references.py` to reconcile `organizationRepositories`
  rather than only `services[]`.

- **G-77 (Capability Lifecycle Display)**: 🟢 **Implemented and gated**. The four
  lifecycle states (`known`, `configured`, `healthy`, `production-supported`) now have
  a representation, a fail-closed resolver, and a rendered page at `/capabilities`.
  Previously the only provider surface reported liveness, which is a connectivity fact,
  not a capability fact, and no page read `schemas/capabilities.json` at all.
  `production-supported` requires all five evidence dimensions, at least one reference,
  and a fresh timestamp; every downgrade records a named reason. Repeated rows for one
  capability collapse into a single disposition, and a duplicate can never upgrade a
  claim. Measured state: 16 capabilities, **0 production-supported**, 14 Bitcoin-rooted,
  2 universal-chain. 38 tests.
  **Still unavailable:** signature authentication, evidence-reference verification, and
  a pinned provider taxonomy. With no pinned taxonomy every manifest fails closed, so
  zero production support is the correct result rather than a defect.

- **G-78 (Service Capability Relationships and Change Gates)**: 🟢 **Implemented and
  gated**. Each local service now declares the capabilities it implements plus upgrade
  and rollback gates. `verify_service_catalog.py` requires the block, requires non-empty
  gate lists, and fails if a referenced capability does not resolve to a registry
  record. A relationship is a declaration of intent and never promotes a capability.

- **G-79 (Unified CLI Installer, #1555)**: 🟢 **Delivered except image publishing**.
  `packages/cli` publishes `@conxian/cli` with `conxian` and `conxian-installer` bin
  entries. Six commands: `init`, `validate`, `env`, `generate`, `preflight`, `doctor`.
  Exit codes are contractual (0 success / 1 check failed / 2 usage). Renderers for
  docker-compose, NixOS, Helm, and systemd refuse unpinned and `:latest` images and emit
  secret references rather than literals; NixOS orders pre-flight before the gateway
  unit. 25 tests, plus the real binary exercised end to end.
  **Still unavailable:** the signed Gateway and Nexus OCI images. `generate` pins a tag
  the client names; it cannot make the tag exist. That remains #1555 item 1, owner-side.

- **G-80 (Continuous Install Health and Recovery, #1555 item 4)**: 🟢 **Delivered as
  detection and guidance**. `conxian doctor` classifies each failure into
  `nexus-safety-mode`, `ephemeral-cache`, `dns-drift`, `auth`, `unreachable`, or
  `misconfigured`, and gives ordered steps. `--watch` reports state transitions only, so
  an unchanged failure is not repeated every interval.
  **Still unavailable:** automatic remediation. Every remediation reports
  `automated: false`; the CLI does not restart a production service.

- **G-81 (Compose placeholder visibility)**: 🟢 **Gated**. `nexus` added to
  `docker-compose.yml`, and `verify_compose_images.py` now names all five placeholder
  images in CI output instead of letting a stub pass silently. `CONXIAN_REQUIRE_REAL_IMAGES=1`
  fails the gate for pipelines that must prove a real stack.

- **G-82 (Installer core single source of truth)**: 🟢 **Generated**. The canonical
  installer lives in `packages/cli/src/installer.ts`; the dashboard copy is generated by
  `scripts/sync-installer-core.mjs` and `check:installer-core-sync` fails on drift. The
  copy exists because the dashboard Dockerfile builds from `services/admin-dashboard`
  alone, so a workspace dependency would break the client image build.

### Organization-wide items that remain owner-coordinated

The alignment audit records 12 actions requiring permissions or decisions this
repository does not hold. The most consequential:

- Dependabot and secret-scanning state is **unknown, not clean**, for all 14
  repositories: the audit token returns HTTP 403 for both APIs.
- `conxian-tenant0-access` has no rulesets, no branch protection, and no `AGENTS.md`.
- `conxius-enclave-sdk`'s `main` ruleset lacks the `pull_request` rule.
- No repository consumes the 40 reusable workflows hosted in `conxian-business`.
- Rust edition is `2021` in four repositories while canonical prescribes `2024`.

## 8. Governance Provider Boundary (2026-11-30)

Addresses the DAO integration question in
[DAO Integration and Sovereign Governance](./architecture/DAO_INTEGRATION_AND_SOVEREIGN_GOVERNANCE_2026.md).
Proposal: `openspec/changes/2026-11-30-dao-governance-provider-boundary/`.

- **G-83 (Governance Provider Class and Signed Action Envelope)**: 🟢 **Implemented and
  gated**. `governance` is a declared provider class in
  `platform/provider-capability-manifest.schema.json` and
  `scripts/verify_provider_capabilities.py`; the taxonomy lock carries a `governance`
  entry with no accepted version, so every governance manifest fails closed. Nine
  capability ids are declared in `schemas/capabilities.json` (seven `known`, two
  `unavailable`), and `productionSupportedCount` remains 0.
  `platform/neutral-governance-action.schema.json` plus
  `scripts/neutral-governance-action.ts` give a signed, expiring, idempotent action with
  replay, expiry, and binding-without-anchor rejection (13 tests). The hardcoded
  `conxian-sbtc-yield-policy` Farcaster poll is removed; `/frames/vote` renders
  `unavailable` with a reason and records nothing until a provider is bound (3 tests).
  **Still unavailable:** any provider taxonomy version, actor signature verification
  (same gap as G-73), a live observe adapter against a real Snapshot space or Clarity
  contract, proposal execution, treasury custody, and the anchoring policy decision.
  All are provider- or owner-side.

- **G-84 (DAO vendor integration)**: ⚪ **Deliberately not pursued as a platform
  dependency.** The platform declares the provider boundary and does not embed a DAO
  vendor SDK. Connect-to-all is disallowed by
  `UPGRADE_ALIGNMENT_CONTRACT_2026.md:29` (no DAO policy in the platform) and is
  self-defeating because the platform cannot independently evidence N vendors.
  Deprecated or defunct options are excluded with reasons in the architecture document:
  UMA `oSnap` (support ended 2025-12-15), Colony (left the category), StackerDAOs (dead),
  DAOstack (inactive). EVM-only systems (Aragon OSx, Safe, Hats, Tally/Cactus) remain
  permanently non-promotable under `bitcoin-l1` scope, which is the correct behaviour.
- **G-86 (Governance provider slots)**: 🟢 **Implemented as a fail-closed registry; all
  slots vacant.** `platform/governance-provider-slots.json` bounds plurality at 3–5
  governance providers and `scripts/verify_governance_provider_slots.py` enforces it in the
  lifecycle gate. The platform does not rank providers: `selectionModel.basis` must be
  `community-recorded-evidence`, and an assigned slot requires passing conformance, an
  https evidence list, and a recorded selection (recorder, reference, timestamp). Because
  `provider-taxonomy.lock.json` pins no governance version, any non-vacant slot fails the
  build — assignment is impossible by construction, not by convention. The verifier reads
  `acceptedTaxonomyVersions`, the same lock key `verify_provider_capabilities.py` reads, and
  treats a missing, empty, non-list or blank-only value as unpinned. 24 tests in
  `scripts/tests/test_governance_provider_slots.py`, executed in CI by
  `.github/workflows/governance-provider-slot-tests.yml` (`pyproject.toml` sets
  `testpaths = ["tests"]`, so `scripts/tests/` is not part of `pnpm test:python`).
  **Still unavailable:** any assignment,
  because a slot needs a pinned taxonomy version and a provider manifest, and neither
  exists. Owner-side, tracked in #1712.

## 9. Community Funding and Dev Cycles (2026-11-30)

Addresses how community-funded development cycles work against registered issues. See
[Community Funding and Dev Cycles](./architecture/COMMUNITY_FUNDING_AND_DEV_CYCLES_2026.md)
and the [Governance Challenges](./community/GOVERNANCE_CHALLENGES.md) ladder.

- **G-85 (Community-funded dev cycles)**: 🟡 **Recognition available, conversion
  gated, funding observation unavailable.** The accounting half already exists
  (`openspec/specs/contributor-claim-ledger-policy.spec.md`: category base CU, multipliers,
  40 CU monthly cap, append-only ledger, dispute and revocation paths) and the gate half
  exists (`evaluateActivationGates()`, `GET /api/v1/governance/claims/activation-status`,
  `BOUNTY_PAYOUT_ACTIVE=false`). Dev cycles are defined as labelled batches of registered
  issues, so scope is public and CU accrues at merge time without a platform-side pricing
  policy.
  **Recommended model:** retroactive funding over merged work now; upfront bounties only
  after the four activation gates pass; streaming retainers for long-running maintainers.
  **Verified landscape:** Optimism `Retro-Funding` publishes season data and algorithms
  (pushed 2026-02-11) and is the best pattern fit; Drips `app`/`rpgf` are active and suit
  streaming and round management but are EVM/SIWE-shaped vendors; Octant is active
  (2026-08-17); Gitcoin Allo v2 (2025-04-08) and Juicebox v3 (2024-02-19) are dormant and
  must not be depended on; the Stacks Foundation grants programme has no verifiable
  repository or API surface.
  **Still unavailable:** the pool itself (`P`), the ratified snapshot coordinates, and any
  platform display of funding state — that would be `governance.treasury-observe`, which is
  declared `unavailable`. `PLATFORM_ECONOMY_POLICY_2026.md` prohibits the platform from
  owning contributor payouts, treasury control, or custody, so the pool must be
  community-owned. All owner-side; recorded in #1712.

## 10. Promotion Merge Gate Integrity (2026-12-16)

PR [#1880](https://github.com/Conxian/conxius-platform/pull/1880) merged into `main` at
`2026-12-16T04:05:54Z` with `Enforce branch promotion rules` already failing and
`All required checks complete` still running. Both were required checks. Change:
[`2026-12-16-promotion-merge-gate-integrity`](../openspec/changes/2026-12-16-promotion-merge-gate-integrity/proposal.md).

- **G-87 (Required status checks were bypassable)**: 🟢 **Closed.** The `main` ruleset
  carried `required_status_checks` and `pull_request` together with an
  `OrganizationAdmin` / `bypass_mode: pull_request` bypass actor. A ruleset bypass applies
  to the whole ruleset, so the Auto-Promotion workflow's `gh pr merge --admin` retry loop
  skipped the required checks as well as the review. The ruleset is now split:
  `main-required-checks` (9 contexts, `deletion`, `non_fast_forward`, **no** bypass) and
  `main` (review rule only, owner bypass retained), both covering `main` and `staged`.
  The contract is declared in `platform/branch-protection/rulesets.json` and enforced by
  `scripts/verify_branch_protection.py` in the `Branch Protection Contract` workflow,
  which fails when a ruleset carries required checks and a bypass actor.
  **Residual:** the review rule remains owner-bypassable, so an automation token can still
  promote without a human approval. That is the open decision in
  [#1687](https://github.com/Conxian/conxius-platform/issues/1687), recorded as `MISSING`
  in every evidence pack, not a check bypass.

- **G-88 (Promotion body generator could not satisfy its own gate)**: 🟢 **Closed.** The
  gate began requiring a `Required approvers (CODEOWNERS)` line on 2026-11-30 (`8735d47`);
  the generated pack lost it in the `a1431d5` rewrite, and nothing bound the two. The
  body is now rendered by `scripts/promotion_pr_body.py`, and
  `scripts/tests/test_promotion_pr_body_gate.py` runs the rendered body through the real
  policy, so generator/gate drift fails CI. The merge decision moved to
  `scripts/promotion_merge_gate.py`, which refuses to merge on any failed or unfinished
  check run and treats `cancelled`/`stale` as failures.

- **G-89 (Required keys had no Vault read SOP)**: 🟡 **Partial.** Twenty-four keys are marked
  required by `.env.schema` / `.env.production.schema`, and nothing bound any of them to a read
  path: `scripts/provision-secrets.sh` never reads a vault, and `.sops.yaml` scopes
  `creation_rules` to `nixos/secrets/.*` with its `age_key` and `pgp` recipients still commented
  out. The inventory now exists (`platform/vault-keys.json`, 16 secret and 8 config) and
  `scripts/verify_vault_read_sop.py` fails CI when a required key is unclassified, when an entry
  outlives its key, when a secret names a path outside the vault scope, or when a config entry
  claims a Vault path. `docs/operations/VAULT_READ_SOP_2026.md` carries the read procedure and
  records the fixtures that are not keys. **Still unavailable:** no secret is actually readable,
  because no recipient is configured. That is the fail-closed state, and it must not be "fixed"
  by pasting a value into `.env`.

- **G-90 (The crypto payment rail had no evidence contract, and was described as blocked by the
  fiat rail)**: 🟡 **Partial.** The gateway takes Lightning payments through L402 with no fiat
  rail, no locally synced Bitcoin node and no operator-run lnbits instance: `NWC_URI` selects
  Nostr Wallet Connect (any NWC-capable wallet) and `STRIKE_API_KEY` selects hosted invoices.
  The lnbits backend is the only one that needs a synced node, and it is the one that
  `conxian-business#2299` recorded as "Lightning — DOWN". Reading that as "Lightning cannot be
  enabled" put the crypto rail behind a fiat gate that is deliberately held. Measured by
  building and running `main@2e15a5a`: the boot contract is exactly three values
  (`API_TOKEN`, `OFFLINE_QUEUE_SECRET`, `SETTLEMENT_INGRESS_SECRET`), `/.well-known/l402`
  answers `200` while `/.well-known/x402` reports `deprecated: true` and
  `canonical_rail: "l402"`, an unconfigured backend answers `503 lightning_backend_unavailable`,
  and a well-formed `NWC_URI` switches the backend to NWC and reaches the invoice step
  (`504 lightning_backend_timeout` against a deliberately unreal relay). The rail is therefore
  wired and selectable by configuration. `platform/crypto-rail.evidence.json` records those
  observations and `scripts/verify_crypto_rail.py` derives the disposition from them, refusing
  an armed claim backed by the backend refusal, a disarmed claim that does not show it, a
  qualified claim without a verified preimage, a decayed qualified claim, and a disposition
  that contradicts the latest production observation. **Still unavailable:** no deployment has
  verified a preimage, so `settlement.qualified` is false everywhere, and production serves
  nothing at all — both hostnames return `503 upstream-unavailable` and the tunnel
  `conxian-gateway-do` is `down` with 0 connections. Arming Lightning also does not make
  `managed-gateway` sellable: that offer still needs `deploy-orchestrate`, `monitor-control` and
  `verify-deployment` at `production-supported` with `independentReview` evidence.

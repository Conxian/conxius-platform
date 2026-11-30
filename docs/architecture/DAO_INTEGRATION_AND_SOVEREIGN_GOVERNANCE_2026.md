# DAO Integration and Sovereign Governance — 2026

## 1. The question

Which DAO systems can plug into Conxian without breaking its decentralisation ethos,
and how do they fit into the platform as it is actually built?

This document answers three things:

1. What the existing contracts already decide (they narrow the answer more than expected).
2. Which DAO systems survive contact with those contracts, verified against their own
   current documentation in November 2026.
3. A phased integration path that adds governance capability without the platform
   acquiring protocol authority, treasury custody, or economic policy.

## 2. What the platform already decides

Nine properties of the current repository constrain every possible answer. They are not
preferences; most are enforced by CI.

| # | Constraint | Source | Consequence for DAO design |
| --- | --- | --- | --- |
| C1 | Platform owns orchestration, catalog, lifecycle, deployment intent, verification, telemetry, operator experience. Gateway, Nexus, protocol, wallet, custody, signing and business authority are external. | `platform/platform.manifest.json` | Governance execution is external. The platform may observe and route it, never perform it. |
| C2 | A capability manifest must declare `custody: false` (`const: false`). | `platform/provider-capability-manifest.schema.json` | A DAO treasury cannot be a platform capability. Treasury is provider-owned and observed read-only. |
| C3 | "No market fees, yield splits, treasury routing, swaps, lending, borrowing, proprietary solver, **DAO policy**, or protocol-specific deployment defaults belong in this platform." | `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md:29` | Quorum, voting weight, delegation rules, proposal thresholds and treasury allocation are **client-owned inputs**. The platform must not hold a default for any of them. |
| C4 | Four lifecycle states (`known`, `configured`, `healthy`, `production-supported`) and five evidence dimensions, fail-closed, with a named reason for every downgrade. | `services/admin-dashboard/src/lib/capability-disposition.ts` | A governance capability starts `known` and stays there until a provider supplies independent evidence. Displaying it authorizes nothing. |
| C5 | Provider identity is an enum: `gateway`, `nexus`, `core`, `sdk`. | `platform/provider-capability-manifest.schema.json` (`provider.id`) | **A DAO could not publish a conforming manifest before 2026-11-30.** The `governance` class is now declared (additive), so a governance manifest validates structurally and still fails closed on taxonomy. |
| C6 | Every provider taxonomy pin is empty, so every manifest fails closed. | `platform/provider-taxonomy.lock.json` | Zero production-supported capabilities is the correct state, and adding a DAO does not change it until a taxonomy version is published. |
| C7 | Under `bitcoin-l1` scope, a capability with `bitcoinRooted: false` must be `unavailable` or `historical`. | `scripts/verify_capabilities_catalog.py:111` | **An EVM-only DAO can never be promoted in this registry.** Only Bitcoin-rooted governance can. |
| C8 | Only `compatible`, `degraded`, `unavailable`, `blocked`, `superseded` are valid platform states, and unknown state is never healthy. | `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md`, `GATEWAY_DECENTRALIZATION_CONTRACT_2026.md` | A missing or stale DAO adapter renders `unavailable`. It never renders "no proposals". |
| C9 | Signed transport already exists: domain/network binding, positive amount, nonce, expiry, idempotency key, route constraints, optional signature. | `platform/neutral-m2m-intent.schema.json` | A governance action should reuse this envelope shape rather than invent a second one. |

Two of these deserve emphasis because they eliminate most of the market:

- **C5 and C7 together mean the platform's own gates already answer the question.** A
  DAO that lives only on an EVM chain cannot become a first-class Conxian capability.
  A DAO anchored on Stacks (Bitcoin finality) or on Bitcoin directly can.
- **C3 means the platform cannot be a DAO.** It can be the *surface* through which a
  client operates its own DAO. Every proposal about "Conxian governance parameters"
  belongs to `conxian-business` or to a community-owned protocol repository, and is
  deferred to issue #1167 by `AGENTS.md` directive 2.

## 3. What is already built in the governance domain

An honest inventory matters, because most of the scaffolding exists and the gap is
narrower than it looks.

### 3.1 Registry state

`schemas/capabilities.json` declared 16 capabilities before this change: 5 `known`,
9 `historical`, 2 `unavailable`, **0 production-supported**. Not one of the 16 was a
governance capability. The string `governance` did not appear in the registry.

It now declares 25: 12 `known`, 9 `historical`, 4 `unavailable`, still
**0 production-supported**. The nine new governance rows are described in §5.1.

### 3.2 Existing governance modules

| Module | What it already models | Reusable for DAO work |
| --- | --- | --- |
| `services/admin-dashboard/src/lib/governance/claims.ts` | Contribution units with category base scores (8/12/6/4/3), impact multipliers (0.5×–2.0×), quality multipliers (0–1.2×), a nine-state claim lifecycle, and revocation reasons including `SYBIL_CONFIRMED` and `EVIDENCE_FALSIFIED` | **Yes — this is a contribution-reputation engine.** It is the natural voting-power source for a contributor house, and it already models sybil revocation. |
| `services/admin-dashboard/src/lib/governance/operators.ts` | Operator types, approval bodies, `minVotesRequired`, required badges for nominee and proposer, renewal intervals, and a `decentralizationImpact` field per template | **Yes — this is a recognition house.** It already separates "who may approve" from "who may be funded". |
| `services/admin-dashboard/src/lib/governance/treasury.ts` | Steward roles (member → council), funding tiers, allocation categories, funding cadence | Partly. The *definitions* are fine; funding execution must stay external (C2, C3). |
| `services/admin-dashboard/src/lib/sidl/voteStore.ts`, `stateStore.ts` | File-backed vote tally with a synchronous write lock | **No — replace.** See 3.3. |

Fourteen governance-related API routes exist under `/api/governance/*` and
`/api/v1/governance/*` (claims, funded roles, operator approval templates, proposal
templates, governance console). The admin surfaces are guarded; 29 of 43 route handlers
call `validateAdminAuth`.

### 3.3 The live governance surface is a placeholder, and it drifts

`/frames/vote` is the only end-user voting surface. Its properties:

- The proposal is **hardcoded**: `const PROPOSAL_ID = "conxian-sbtc-yield-policy"`.
- Voting weight is **1 per Farcaster FID**, with no quorum, no delegation, no snapshot
  of holdings, and no expiry.
- `POST /frames/vote` reads `payload.untrustedData.fid` and records the vote. The
  `trustedData.messageBytes` field is present in the type and **never verified**, so the
  write path is unauthenticated by construction. The admin route
  `/api/governance/votes` does call `validateAdminAuth(req, "write:governance")`; the
  frame does not.
- The tally is a local JSON file (`.sidl-state.json`), not evidence.
- Nothing binds the result to any execution.

Two findings follow, and both are material:

1. **It contradicts the economy policy.** A proposal named `conxian-sbtc-yield-policy`
   is precisely the category `PLATFORM_ECONOMY_POLICY_2026.md` prohibits the platform
   from owning ("yield splitting or rewards allocation"). The platform is currently
   soliciting votes on a policy it is forbidden to hold.
2. **It is governance theatre by the repo's own standard.** The platform's evidence
   contract requires a provider, a schema version, a reference and a rollback path
   before a capability counts. A file-backed FID poll has none of them, yet it is the
   most visible governance artefact in the product.

This is the single highest-value thing to fix, and it is independent of which DAO
vendor is chosen.

**Resolved 2026-11-30.** The hardcoded proposal is gone from `defaults.ts`, and the frame
now renders `unavailable` with a reason when no governance provider is bound. The
buttons read "Signal" rather than "Vote", and the image states that binding governance is
provider-owned. See §11 for what changed and what did not.

## 4. The DAO landscape, verified November 2026

Status was checked against each project's own documentation and repository activity, not
against ecosystem marketing.

### 4.1 Tier 1 — Off-chain signal (lowest risk, highest portability)

**Snapshot** (active; `snapshot-labs/sx-monorepo` pushed 2026-11-30)

- Off-chain, gasless voting with flexible voting strategies and seven voting types
  including weighted, approval, quadratic, ranked-choice and abstain.
- Voting power is computed by off-chain strategy modules. The documented `api` strategy
  "retrieves voting power from an external offchain API", alongside 400+ stock strategies
  and custom ones. **This is the unlock**: a Conxian space can take voting power from a
  Stacks balance served over HTTP, with no EVM token and no custom chain integration. Up
  to 4 strategies combine by default (12 on a paid space).
- The built-in network list is EVM, and adding a network is an EVM-only paid plan. There
  is **no native Stacks or Bitcoin network**, so the `api` strategy is the path rather
  than a stock one.
- Creating a space requires an ENS domain and an Ethereum Mainnet account (stated in the
  Safe integration guide). A one-off admin cost, not a runtime dependency.
- **Snapshot X** is the fully on-chain variant (EVM and Starknet) with pluggable
  execution strategies. Two are relevant: `SimpleQuorum` (for > against and total >
  quorum) and `OptimisticQuorum` — optimistic governance as a first-class primitive.
- Operational features that matter for a control plane: Hub GraphQL API, API keys,
  webhooks, subgraphs, aliases (delegate signers), and an MCP server.

Fit: **excellent for deliberation and signalling; unusable as an execution layer here**
because it is EVM-only and off-chain. It also carries the classic risk that a passed
vote binds nothing.

### 4.2 Tier 2 — On-chain execution on EVM

| System | Verified state | Fit for Conxian |
| --- | --- | --- |
| **Aragon OSx** (`aragon/osx`, pushed 2026-11-11) | Small core (holds assets, executes arbitrary actions, owns a permission database) plus plugins for governance, membership and asset management. Aragon now sells security engineering around **dual governance** — e.g. Morpho Guardians V2, where depositors veto curator actions by locking existing vault shares — and a **confidential voting plugin** built on Zama. | The *patterns* are the best in the market: permission-scoped execution, timelock plus veto, dual-house checks. The *product* is EVM and enterprise-services-shaped. Use as a reference design; adopt only for EVM clients. |
| **Safe** (safe.global: $1T+ volume, $60B+ assets, 60M+ accounts) | Smart account plus modules and guards: automation, spending limits, whitelists, timelocks, recovery, and Zodiac-style governance modules. | The reference standard for "treasury that is not a platform feature". Correct choice when a client already holds EVM treasury. Never becomes a Conxian capability (C2). |
| **Hats Protocol** (`hats-protocol/hats-protocol`, core contracts last pushed 2024-07-23) | Programmable on-chain roles as a tree, with eligibility, revocation, claimability, and linking to permissions/authorities. | The right *model* for operator and steward roles. Contract activity is quiet; treat as stable-but-frozen and prefer modelling roles in the existing operator registry unless on-chain roles are required. |
| **Tally** | Now rebranded **Cactus** ("Tally is now Cactus"), EVM Governor explorer and voting UX. | Do not take a dependency on the brand. The Governor interface it renders is the de-facto EVM standard if an EVM client needs it. |

### 4.3 Tier 3 — Bitcoin and Stacks native (the only promotable tier under C7)

| Option | Verified state | Fit |
| --- | --- | --- |
| **Clarity modular DAO** (`MarvinJanssen/executor-dao`) | "A modular DAO written in Clarity for the Stacks blockchain", structured as a small executor plus `extensions/`, `proposals/` and `traits/`. 52 stars, last push 2022-07-11. | The best existing shape for a Bitcoin-anchored DAO: minimal executor, capability-style extensions, proposal contracts as traits. **Dormant, unaudited, no maintainer.** Not a dependency, and not a reimplementation target — writing a Clarity DAO is exactly the in-house build this programme declines to fund (§5.1.1). There is no maintained alternative either: a GitHub search on 2026-11-30 for Clarity multisig contracts returns only 0-star repositories, none audited. |
| **SIP process** (Stacks Improvement Proposals) | Off-chain, forum-and-review based protocol governance with on-chain activation by miners and stackers. | The correct precedent for *protocol* changes. Not a product surface. |
| **Quadratic voting in Clarity** (community repo, 2025-12) | Small community implementation of QV for Stacks DAOs. | Mechanism available if a client wants it; not production evidence. |
| **StackerDAOs** | The project site no longer resolves. | **Defunct.** Do not cite or plan against it. |

### 4.4 Tier 4 — Mechanisms worth copying, not vendors worth adopting

| Mechanism | Source | Why it fits the ethos |
| --- | --- | --- |
| **Optimistic governance** (propose, execute after a challenge window unless vetoed) | Snapshot X `OptimisticQuorum`; Aragon timelock-plus-veto | Matches Conxian's existing optimistic pattern (BitVM challenge windows, typed `blocked` state). Cheap for routine changes, safe for contested ones. |
| **Futarchy / decision markets** | MetaDAO (decision markets, conditional pass/fail markets, TWAP finalisation) | Attractive for parameter choices where the objective is measurable. Expensive to run, easy to manipulate at low liquidity. Suitable for a later phase, not phase 1. |
| **Bicameral houses** | Optimism (Token House and Citizens House) | Directly maps onto the two structures already in the repo: a **contributor house** from `claims.ts` CU and an **operator house** from `operators.ts` recognition. Different franchise, different veto. |
| **Private, receipt-free voting** | MACI (zk, anti-collusion, receipt-free) | The mitigation for vote-buying, which FID-based polling cannot resist at all. EVM-only today; the pattern is portable. |
| **Decentralised arbitration** | Kleros | A dispute layer for `SYBIL_CONFIRMED` / `EVIDENCE_FALSIFIED` claims that `claims.ts` already defines. |
| **Bitcoin-native contributor payouts** | Bisq DAO (BSQ) | Proof that a DAO can pay contributors on Bitcoin rails without a foundation. Useful precedent for the protocol handoff (#1167). |
| **Optimistic oracle** | UMA `OptimisticOracleV3` | Mechanism is sound, but **`oSnap` is deprecated effective 2025-12-15** and will no longer execute transactions from a Safe. Do not build on oSnap. |

### 4.5 Excluded, with reasons

| Excluded | Reason |
| --- | --- |
| **Colony** | Pivoted from a DAO framework to "DeFi for Teams" payment tooling; early access closed; migrated from Gnosis Chain to Arbitrum One. It is no longer a governance framework. |
| **UMA oSnap** | Deprecated 2025-12-15; execution support ends. |
| **StackerDAOs** | Domain dead; no maintainers. |
| **DAOstack** | Inactive for years; no maintained contracts or tooling. |
| **Moloch v3 / Baal / DAOhaus** | Still present (`HausDAO/*` active) but small, EVM-only, and none of it satisfies C5–C7. Worth reading for the "rage quit" mechanism; not worth integrating. |
| **Tally as a dependency** | Rebranded to Cactus; EVM-only; it is a UI over Governor, not an authority. |

## 5. The fit: a five-layer plug-in model

The integration is not "install a DAO". It is "declare a governance provider class and
let each layer be supplied by whichever system the client already trusts". Every layer
maps onto a surface that exists today.

```
Layer 4  DISPUTE          Kleros / Clarity challenge window        → provider
Layer 3  EXECUTION        Clarity executor-dao / Safe module       → provider (never platform)
Layer 2  TALLY            provider read adapter → /capabilities    → platform displays only
Layer 1  SIGNAL           Snapshot space / signed action envelope  → provider or signed local
Layer 0  MEMBERSHIP       operator registry + claims.ts + badges   → already built
```

### 5.1 The decision: modularise behind one boundary, do not connect to all

Three shapes were considered. The recommendation is the third, and the first is not
merely risky but disallowed by C3.

| | A. Connect to all | B. Adopt one vendor | C. Modular provider boundary |
| --- | --- | --- | --- |
| Contract fit | Fails C3: normalising every vendor into one platform-side flow means the platform owns quorum, weighting and routing defaults | Fails C3 the moment the vendor ships defaults the platform then honours | Fits: the platform owns transport, display and lifecycle only |
| Trust surface | N vendor SDKs, N auth schemes, N upgrade cadences inside the platform | One vendor's incident is the platform's incident | Each adapter is bounded, replaceable, and behind a client-set binding |
| Deprecation exposure | Every dead vendor is a maintenance liability forever | Total (oSnap ended support 2025-12-15; Colony left the category) | Per-provider: retire a manifest, keep the interface |
| Promotion honesty | Impossible: the platform cannot independently evidence N vendors, so every row would sit at `known` or be overstated | The platform inherits the vendor's claims | Each provider is evidenced separately; the disposition model already works this way |
| Cost to add provider N | New integration, new tests, new review surface | Zero, and zero choice for the client | One manifest plus one adapter against a fixed interface |
| Client fit | Every client gets features it did not ask for | Every client gets the same vendor whether it fits or not | Client picks at install time (`CONXIAN_GOVERNANCE_PROVIDER`) |

Connect-to-all is also self-defeating on its own terms. A governance integration is only
worth having if the platform can say *which* provider produced a record and *how fresh*
the evidence is. The capability contract already refuses to display an unevidenced claim;
connecting to every vendor would produce a wall of `known` rows and no trustworthy
answer, which is a worse outcome than the narrow, honest surface.

Modularisation here means four concrete things:

1. **One interface.** `observe` → `route` → `delegated-execute`, expressed as the nine
   capability ids in §5.2. Nothing else is added to the platform.
2. **One manifest per provider.** A governance provider publishes a capability manifest
   and a taxonomy version; the platform ingests it through
   `scripts/verify_provider_capabilities.py`, not through bespoke code.
3. **No vendor SDK in the platform.** Adapters speak HTTP/JSON or chain RPC to the
   provider. A vendor library inside `services/admin-dashboard` would re-couple the
   platform to that vendor's release cadence.
4. **Client-set binding.** The provider is chosen per install
   (`CONXIAN_GOVERNANCE_PROVIDER`, `CONXIAN_GOVERNANCE_PROPOSAL_ID`). No default exists,
   and with no binding the surface renders `unavailable` rather than falling back.

Explicitly rejected: a platform-side "governance hub" that normalises every vendor into
one policy engine (that is DAO policy by another name), any default vendor, and any
embedded vendor SDK.

### 5.1.1 Buy the primitives, build only the adapter

The governing rule is: **do not build what the market already does better.** Conxian's
value is the routing, evidence and lifecycle layer, not quorum maths, voting strategies,
proposal UIs, dispute courts or multisig execution. Every layer below has a market leader
that should be adopted as a product, not reimplemented.

| Layer | Best in industry (verified) | Conxian builds |
| --- | --- | --- |
| Signal / voting UX | **Snapshot** — 400+ strategies, the `api` strategy for Stacks-side power, weighted/quadratic/ranked-choice, delegation, aliases, Hub API, webhooks, MCP server | An HTTP read adapter. No voting UI. |
| Tally / results | Snapshot Hub GraphQL, or the provider's own read API | A display adapter that stamps provider identity, height and freshness. |
| Execution (EVM) | **Safe** modules and guards, or **OpenZeppelin Governor** | Nothing. The client's treasury executes. |
| Execution (Stacks) | **No market leader.** `executor-dao` is dormant since 2022; every Clarity multisig found is a 0-star repo | Nothing — and no Clarity DAO is written. Phase 1–3 ship signal only; a client that needs on-chain Stacks execution supplies its own contract and we display the receipt. |
| Dispute | **Kleros** (EVM arbitration) | A read adapter for claim outcomes. |
| Private voting | **MACI** (EVM, receipt-free, anti-collusion) | Nothing. Optional provider, later phase. |
| Roles | **Hats Protocol** model | Nothing on-chain; roles stay in the operator registry. |

Two consequences follow, and they cut against the instinct to "just use the best tool":

1. **The Stacks execution gap is real and should be left open, not closed by us.** There
   is no best-in-industry Clarity DAO to adopt. The alternatives are to write one
   (rejected: unaudited, unmaintained ecosystem, high cost, no differentiation) or to run
   governance as signal and let the client own execution with whatever it already trusts.
   Signal-only is the honest phase-1 answer.
2. **Adopting a vendor does not mean embedding it.** The adapter talks HTTP/JSON to the
   provider. A vendor SDK inside `services/admin-dashboard` would re-couple the platform
   to that vendor's release cadence and make its incident ours.

The line to hold: the platform may depend on a vendor's *service*; it must not depend on
a vendor's *library*, and it must never inherit a vendor's defaults as its own policy.

### 5.2 Capability taxonomy to declare

These identifiers satisfy the manifest regex
(`^[a-z][a-z0-9]*(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*){1,4}$`), carry
`custody: false`, and are Bitcoin-rooted wherever the provider is Stacks-anchored.

| Capability id | operationClasses | Owner | Platform behaviour |
| --- | --- | --- | --- |
| `governance.membership-observe` | `observe` | provider | Render roles and eligibility from the operator registry and any provider roles. Read-only. |
| `governance.proposal-observe` | `observe` | provider | Render proposals with a content digest, provider identity, observed height, and freshness. Stale ⇒ `unavailable`. |
| `governance.proposal-submit` | `write` | provider | Relay a client-authored, content-addressed proposal. Platform never authors policy. |
| `governance.vote-cast` | `write` | provider | Relay a signed vote envelope. Wallet signs; platform never holds a key. |
| `governance.tally-observe` | `observe` | provider | Display the provider's tally with evidence reference. Platform never computes quorum. |
| `governance.delegate-observe` | `observe` | provider | Display delegation state. |
| `governance.proposal-execute` | `write` | provider | **Not a platform capability.** Declared `unavailable` so the boundary is visible; the platform displays the provider receipt only. |
| `governance.dispute-open` | `write` | provider | Relay a dispute referencing a claim or proposal digest. |
| `governance.treasury-observe` | `observe` | provider | Aggregate-only treasury *observation*, never routing (C2). Declared `unavailable`; custody never enters platform state. |

`governance.proposal-execute` and `governance.treasury-observe` are declared in the
registry as `unavailable` with a note stating that execution and custody are
provider-owned. That is the honest representation, and `verify_capabilities_catalog.py`
already requires the note.

### 5.3 The signed governance action envelope

`platform/neutral-m2m-intent.schema.json` proves the repo already knows how to express a
signed, replay-safe, expiring action. A vote is not a payment, so it needs a sibling
document rather than a reuse — `platform/neutral-governance-action.schema.json` with the
same discipline:

- `schemaVersion`, `actionId`, `domain`, `actor` (`id` + `keyId`), `provider`
  (`id` + `capabilityId`),
- `proposalDigest` (`sha256:` over the canonical proposal document),
- `selection` — `{ kind, options, weights? }` where `kind` is `single-choice`,
  `weighted`, `approval` or `abstain`,
- `weightSource` — the stated origin of the actor's voting power. Required, because the
  platform holds no default,
- `binding` — `true` only when the action can change provider state,
- `nonce`, `expiresAt`, `idempotencyKey`,
- `anchor` — `{ family, height, blockHash? }`, required when `binding` is `true`,
- `signature` — `{ algorithm, keyId, value }`, required when `binding` is `true`.

The `anchor` field is the Bitcoin-native requirement made explicit: a governance record
that cannot say which Bitcoin block it is anchored to is not final, and should render
`unavailable` rather than "passed".

Proposal bodies should be content-addressed the same way agent discovery already
content-addresses context files (`schemas/agent-discovery-trust.schema.json`: `tier`,
`priority`, `content_digest`). A proposal becomes a digest, not a mutable row, which is
what makes an off-chain vote auditable after the fact.

### 5.5 Provider slots — bounded plurality, competitive assignment

The modular decision needs a number, or it degrades into "support everything". The
platform supports **three to five governance provider slots**, declared in
`platform/governance-provider-slots.json` and enforced by
`scripts/verify_governance_provider_slots.py`.

Why a bound at all: unbounded plurality means every adapter is maintained forever and no
client can tell which providers are actually used. A bound forces the ecosystem to
converge, and the conformance bar makes the competition about evidence rather than
lobbying.

**The platform does not rank providers.** It records that a human recorded a decision,
with a reference. `selectionModel.basis` is `community-recorded-evidence`, and the
verifier rejects any other basis. This is the same discipline as every other provider
capability: the platform may not assert what it cannot evidence.

| Criterion | Requirement | Who measures |
| --- | --- | --- |
| Conformance | Pass required to hold a slot | Deterministic suite, `fail` blocks assignment |
| Observed adoption | Recorded count of bound client deployments | Community, with a reference |
| Observation freshness | Median staleness against the agreed window | Community, with a reference |
| Dispute rate | No unresolved dispute may exist | Community, with a reference |

**Assignment is impossible today, by construction.** A slot may only leave `vacant` once a
governance taxonomy version is pinned, and none is. The verifier enforces that directly:
with `provider-taxonomy.lock.json` carrying an empty `acceptedTaxonomyVersions` list for
`governance`, any non-vacant slot fails the build. The registry therefore ships with
`slots: []` and the gate reports `0/5 declared, 0 assigned`.

This mirrors how the wider ecosystem solves the same problem, and the analogue is
deliberate:

- **Ethereum client diversity** — multiple implementations, one protocol, with a
  supermajority assumption so no single client can finalise alone. Plurality is bounded by
  the protocol, not by a vendor list.
- **Staking operator sets** — committees cap the operator count so the set stays
  reviewable, and admission is evidence-based.
- **Optimism's two-house governance** — a fixed structure with a defined franchise,
  rather than an open set of decision bodies.

Conxian's version is the same shape at a smaller scale: a fixed number of slots, a
conformance gate, evidence-based admission, and a recorded revocation path. A slot returns
to `vacant` on conformance failure, an unresolved dispute, a withdrawn taxonomy version, or
silence for the agreed window — and the revocation is recorded, never silent.

### 5.6 What each client type should run

| Client | Membership | Signal | Execution | Why |
| --- | --- | --- | --- | --- |
| Single-operator install (`@conxian/cli`) | Operator registry, no token | Snapshot space or signed envelopes | Clarity executor-dao treasury the client owns | Zero new trust assumptions; the platform stays a control plane. |
| Community-owned protocol (#1167) | Bicameral: contributor house (`claims.ts` CU) + operator house (`operators.ts`) | Snapshot with a custom strategy reading Nexus | Clarity treasury with timelock plus optimistic veto | Mirrors Optimism's two-house design using structures already coded here. |
| Enterprise / institutional | RBAC, no public vote | Aragon OSx or Safe with timelock | Safe modules and guards | Their treasury already lives on EVM; C7 correctly marks it non-Bitcoin-rooted and therefore non-promotable in *this* registry. |
| Agent economy | Agent manifests + M2M keys | Decision markets (futarchy) for measurable parameters | Provider contract | Agents already have signed identities; markets suit parameters with observable outcomes. |

## 6. Sequencing

Each phase has an explicit gate and an explicit "still unavailable" list, in the style
the repo already uses in `docs/GAPS.md`.

**Phase 0 — declare, do not claim.** Add the `governance` provider class (a schema
minor bump under Upgrade rule 1), add the nine capability ids as `known`/`unavailable`,
add a `governance` entry to `provider-taxonomy.lock.json` with an empty accepted list.
Gate: `check:capabilities-catalog` and `check:provider-capabilities` pass; the
`/capabilities` page shows governance rows at `known`. Still unavailable: everything.

**Phase 1 — observe only.** Read-only adapters for one Snapshot space and one Clarity
contract. Render proposals, tallies and delegation with provider identity, observed
height and freshness. Gate: a stale adapter renders `unavailable`, never an empty list.
Still unavailable: any write, any execution.

**Phase 2 — signed signal.** Ship `neutral-governance-action.schema.json` with tests
mirroring `validate_neutral_m2m_intent.test.ts`. Votes are signed by the actor's key,
stamped with a burn-block height, and idempotent. Gate: replayed nonce and expired
`expiresAt` are both rejected. Still unavailable: binding a vote to execution.

**Phase 3 — provider execution.** A client-owned Safe module (adopted, not written here)
executes. The platform displays the provider receipt. Gate: the platform holds no key
and no treasury route exists in `platform/**`. Still unavailable: cross-provider
governance portability.

**Phase 4 — dispute and privacy.** Kleros-style arbitration for claim revocation, and a
private-voting option if a client's threat model requires anti-collusion. Gate: a
disputed claim resolves to a recorded outcome with an evidence reference.

## 7. Failure modes to design against

1. **Governance theatre.** A vote that binds nothing is worse than no vote, because it
   manufactures legitimacy. Every displayed proposal must state whether it is binding,
   and by which provider.
2. **Sybil franchise.** One-FID-one-vote (today's frame) and one-address-one-vote are
   both trivially captured. Voting power must derive from a stated, auditable source —
   CU, holdings at a height, or a badge — and the source must be visible in the UI.
3. **Custody creep.** The first treasury write route added to the platform destroys the
   no-custody guarantee permanently. `custody: const false` exists to prevent it.
4. **DAO-policy creep.** A default quorum, a default voting weight, or a default
   proposal template *is* policy. C3 forbids it; per-client configuration is the answer.
5. **Vendor deprecation.** oSnap went from "the" optimistic-governance answer to
   deprecated. Depend on *contracts and schemas*, not on a hosted product, and keep the
   provider class plural.
6. **Unanchored finality.** An off-chain tally with no Bitcoin anchor cannot be audited
   later. Stamp the anchor or render `unavailable`.
7. **Authority drift.** Adopting a DAO must not read as the platform acquiring protocol
   authority. Per `AGENTS.md` directives 2 and 7, protocol ownership remains deferred to
   #1167.

## 8. Knowledge base review

The self-evolving KB is structurally sound but has four defects worth recording.

| Finding | Evidence | Effect |
| --- | --- | --- |
| A relationship key exists with no matching entry | `.knowledge-store.json` has 8 relationship keys for 7 entries; `gap-synthesis-test-coverage` dangles | Silent. The validator checks dangling *targets* only (`scripts/kb/validate_store.py:106-111`), not dangling keys, so `check:knowledge-store` reports PASS. |
| The graph has zero edges | `sum(len(v) for v in relationships.values()) == 0` | The KB cannot answer "what depends on what", which is the main reason to keep a graph rather than a list. |
| The update proposals are stale relative to the store | `.kb-updates.json` cites "58 test files for 218 TypeScript files" and 26.6%; the store says 63/246 and 25.6% | Anyone reading the proposals gets superseded numbers. Regenerate with `pnpm kb:patterns && pnpm kb:update`. |
| Governance is absent from the KB entirely | 7 entries: 2 metric, 3 pattern, 1 research, 1 gap. The one research entry covers infrastructure (BitVM, Ark, ctUSD, DWNs), not governance | The KB has no prior art for this document, which is why it is being written as a new artefact rather than an update. |

Recommended paired fix (must land together, or CI fails closed on the existing store):
prune dangling keys in `scripts/kb/compact-store.ts` **and** reject dangling keys in
`scripts/kb/validate_store.py`. Fixing only the validator turns a silent defect into a
red build with no repair path.

**Partially resolved 2026-11-30.** The two governance entries added here
(`research-dao-governance-landscape-2026`, `pattern-agent-governance-provider-boundary`)
are mutually linked, so the graph now has two edges and is no longer edgeless. The
dangling `gap-synthesis-test-coverage` key was pruned from the store. The *code* fix —
rejecting dangling keys in the validator so this cannot recur — is still open, because it
must land with the compaction change in the same commit.

## 9. Open questions for owners

1. **#1167 (protocol handoff)** — whether a community-owned protocol adopts a bicameral
   model, and who the founding franchise is. Not agent-executable.
2. **Provider taxonomy** — the `governance` provider class needs an accepted taxonomy
   version before any governance capability can leave `known`.
3. **Signature verification** — Phase 2 assumes the platform can verify an actor
   signature. That does not exist yet for any provider (`docs/GAPS.md`, G-77).
4. **Anchoring policy** — whether a Stacks height is sufficient finality evidence, or
   whether a Bitcoin L1 anchor is required for governance records specifically.

## 10. Summary

The platform is unusually well prepared for this. It already has the two hardest pieces:
a contribution-reputation engine (`claims.ts`) and a role-recognition model
(`operators.ts`), plus a fail-closed capability contract that refuses to overstate them.

What it lacks is a governance *provider class*, a signed governance envelope, and an
anchor field. Those are small, additive changes.

The DAO market, by contrast, narrows sharply under the platform's own rules. Off-chain
Snapshot is a good signal layer and a poor execution layer. Aragon, Safe, Hats and
Tally/Cactus are EVM and therefore permanently non-promotable under the `bitcoin-l1`
scope. Colony has left the category, oSnap is deprecated, StackerDAOs is dead, and the
one Bitcoin-native modular DAO pattern (Clarity `executor-dao`) is dormant and
unaudited.

So the recommendation is deliberately unglamorous: **declare the provider class, build
the observe-only adapter, ship the signed envelope, and let clients own execution.** The
single most valuable change is not adopting a DAO — it is retiring the hardcoded
`conxian-sbtc-yield-policy` Farcaster poll that currently asks users to vote on a policy
the platform is forbidden to hold.

## 11. Implementation status (2026-11-30)

**Amendment (2026-11-30, after owner review):** the earlier reading of §4.3 — reimplement
the `executor-dao` shape in Clarity — is withdrawn. See §5.1.1: adopt the market leader at
every layer, build only the adapter, and leave Stacks on-chain execution as a client-owned
provider gap rather than an in-house build. Nothing in the landed implementation changes;
what changes is that no Clarity DAO is now on the roadmap.

Phases 0 and 2 are landed. Phase 1 (live adapters) is not, because it needs a provider
to point at.

| Item | File | State |
| --- | --- | --- |
| `governance` provider class | `platform/provider-capability-manifest.schema.json` (`provider.id`), `scripts/verify_provider_capabilities.py` (`PROVIDER_IDS`) | **Done.** Additive enum change. A governance manifest now validates structurally and is rejected on taxonomy. |
| Governance taxonomy pin | `platform/provider-taxonomy.lock.json` | **Done, deliberately empty.** Every governance manifest fails closed until a provider publishes a version. |
| Nine capability ids | `schemas/capabilities.json` (25 records, 12 `known`, 4 `unavailable`), `firstWaveCapabilitySet`, `registryStatus.governanceBoundary` | **Done.** Seven `known`, two `unavailable` (`governance.proposal-execute`, `governance.treasury-observe`). `productionSupportedCount` stays 0. |
| Owner namespace | `scripts/verify_service_catalog.py` (`OWNER_NAMESPACE`) | **Done.** `governance` added so the ids resolve as `governance.<id>`. |
| Signed action envelope | `platform/neutral-governance-action.schema.json` | **Done.** Closed object; `anchor` and `signature` required when `binding` is `true`; `weightSource` required; no quorum, weight or fee field exists to add. |
| Envelope evaluation | `scripts/neutral-governance-action.ts` | **Done.** Replay, expiry, binding-without-anchor and binding-without-signature are rejected with a named reason. |
| Envelope tests | `scripts/validate_neutral_governance_action.test.ts` | **Done.** 13 tests, `pnpm test:neutral-governance-action`. |
| Governance provider fixture | `tests/fixtures/provider-capabilities/rejected-governance-taxonomy-drift.manifest.json` | **Done.** Proves the class is recognised and still fails closed on taxonomy. |
| Hardcoded yield poll | `services/admin-dashboard/src/lib/sidl/defaults.ts` | **Removed.** No proposal is seeded. |
| Vote frame | `services/admin-dashboard/src/app/frames/vote/route.ts`, `.../image/route.tsx` | **Done.** Provider-gated; `unavailable` render with a reason and no write path when unbound; "Signal" wording; image states the signal is non-binding. |
| Frame tests | `services/admin-dashboard/src/tests/governanceFrame.test.ts` | **Done.** 3 tests: unavailable render, no vote recorded, configured binding labels the tally non-binding. |
| Provider slot registry | `platform/governance-provider-slots.json`, `scripts/verify_governance_provider_slots.py` | **Done, all slots vacant.** Bounded plurality at 3–5 slots. A non-vacant slot fails the build while no governance taxonomy version is pinned, so assignment is impossible by construction. |
| Slot tests | `scripts/tests/test_governance_provider_slots.py`, `.github/workflows/governance-provider-slot-tests.yml` | **Done.** 24 tests covering the bound, vacant-slot contamination, unpinned assignment, conformance, selection evidence, duplicate providers, namespace escape, the happy path, and a drift guard asserting the verifier reads `acceptedTaxonomyVersions` — the key the provider capability gate reads. The workflow runs them because `pyproject.toml` scopes `testpaths` to `tests/`. |

The boundary in §5.1 is now machine-enforced rather than documented. `verify_platform_economy.py`
asserts that any offer naming execution or treasury capability stays `deliveryMode: client-owned` and
`unavailable`, and that every capability in a provider manifest declares `custody: false` — a missing
key fails, because absence is not a prohibition. Ten tests in `tests/test_platform_economy_scan.py`
cover it, and the check now runs inside `scripts/ci/run-lifecycle-control-gates.sh`. Until this change
it ran nowhere, which is why it had been failing on `dev` while the governance boundary was working
correctly: a substring scan cannot distinguish a prohibition from a claim.

Verification run on 2026-11-30:

- `python3 scripts/verify_capabilities_catalog.py` — PASS (25 records, 0 production-supported).
- `python3 scripts/verify_provider_capabilities.py` — PASS (0 manifests; live lock pins nothing).
- `python3 scripts/verify_governance_provider_slots.py` — PASS (0/5 slots declared, 0 assigned, taxonomy pinned=no).
- `python3 scripts/verify_service_catalog.py`, `verify_repository_references.py`,
  `verify_platform_economy.py`, `verify_documentation.py` — PASS.
- `validate_provider_capabilities.test.ts` — 23 tests pass, including the governance fixture.
- `validate_neutral_governance_action.test.ts` — 13 tests pass.
- `scripts/tests/test_governance_provider_slots.py` — 24 tests pass via `unittest discover`.
- `services/admin-dashboard` — 48 test files, 452 tests pass; `tsc --noEmit` clean.

Still unavailable, and it must stay that way until an owner acts:

1. **Any governance provider taxonomy version.** Without one, every governance capability
   is `known` at best and no manifest is accepted.
2. **Actor signature verification.** `evaluateGovernanceAction` checks presence and shape,
   not cryptographic validity. Same gap as G-77 for every other provider.
3. **A live observe adapter.** Nothing calls a real Snapshot space or Clarity contract yet.
4. **Execution and treasury custody.** Provider-owned by contract. The platform declares
   these `unavailable` and holds no key, no route and no default.
5. **Anchoring policy for governance records.** Whether a Stacks height is sufficient or a
   Bitcoin L1 anchor is required is an owner decision (open question 4).

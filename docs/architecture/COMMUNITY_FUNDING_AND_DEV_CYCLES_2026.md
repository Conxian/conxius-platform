# Community Funding and Dev Cycles — 2026

## 1. The question

How does the community fund development cycles for work registered in this repository,
without the platform holding money, paying contributors, or implying an economic policy
it is forbidden to own?

The short answer: the platform already has the *accounting* half and the *gate* half. It
has never had the *pool*, and it must not. This document records what exists, what the
funding landscape actually offers as of November 2026, and how a dev cycle maps onto
registered issues.

## 2. What is already built

Most of the machinery exists and is switched off. That matters, because it means funding
does not require new platform behaviour — it requires an owner decision and a pool.

| Mechanism | Where | State |
| --- | --- | --- |
| Contribution taxonomy and CU formula | `openspec/specs/contributor-claim-ledger-policy.spec.md` §3–§5 | Normative. `SECURITY_HARDENING` 12, `CORE_PROTOCOL_CODE` 8, `RELIABILITY_OPS` 6, `PRODUCT_DOCS_RESEARCH` 4, `COMMUNITY_ENABLEMENT` 3 base CU, then impact and quality multipliers |
| Append-only ledger, disputes, revocation | same spec §7–§9 | Normative. Includes `SYBIL_CONFIRMED` and `EVIDENCE_FALSIFIED` revocation paths |
| Pre-activation concentration cap | same spec §6.1 | 40.00 CU per contributor per UTC month, with `CAP_DEFERRED` events for the excess |
| Activation gates | same spec §10, implemented in `evaluateActivationGates()` | Four gates, all must be true: 60 days continuous mainnet stability; audited payout path plus `BOUNTY_PAYOUT_ACTIVE=true`; 6 months operating runway after allocation; governance ratification of the snapshot coordinates |
| Gate status surface | `GET /api/v1/governance/claims/activation-status` | Read-only, admin-authenticated, reports each gate and the aggregate |
| Snapshot conversion | same spec §11 | `conversionRate = P / totalEligibleCuAtSnapshot`, with post-snapshot integrity rules |
| Bounty rules | `docs/BOUNTY_POLICY.md` | Five rules: code-scoped only, acceptance criteria before funding, first valid submission, no payout without merge, void on human-gate |
| Payout enablement runbook | `docs/runbooks/MAINTAINER_BOUNTY_RUNBOOK.md` | ALEX vault principal, registered flow evidence, UBI identity, `BOUNTY_PAYOUT_ACTIVE` |
| Prohibitions | `docs/architecture/PLATFORM_ECONOMY_POLICY_2026.md` | The platform must not own "founder, contributor, or protocol payouts", "treasury control or asset custody", "yield splitting or rewards allocation" |

Two consequences follow, and they are the whole design:

1. **Recognition already precedes money.** Pre-activation CU is explicitly non-monetary.
   A contributor can accrue recognition today with no funding rail at all.
2. **The platform cannot be the payer.** Every mechanism above is either an accounting
   record or a gate. None of them moves funds, and the economy policy forbids adding one.

## 3. Constraints any funding model must satisfy

| # | Constraint | Source |
| --- | --- | --- |
| F1 | The platform must not pay contributors, hold a pool, or route value. | `PLATFORM_ECONOMY_POLICY_2026.md`, "Prohibited platform economics" |
| F2 | No custody, no signing, no key material in platform state. | `platform/provider-capability-manifest.schema.json` (`custody: const false`) |
| F3 | No fee, spread, yield or reward rate may be implied by the platform. A missing configuration means no fee, never a fallback. | `PLATFORM_ECONOMY_POLICY_2026.md`, "Default economics" |
| F4 | Conversion stays disabled unless all four activation gates are true. | `contributor-claim-ledger-policy.spec.md` §10 |
| F5 | Recognition must precede money, and must be revocable on sybil or falsified evidence. | spec §8–§9 |
| F6 | Funding status, if displayed at all, is *observed* provider evidence, never a platform assertion. | `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md` |
| F7 | No vendor dependency for the funding rail. A dead funding product must not take the ledger with it. | This document, §4 |

## 4. The funding landscape, verified November 2026

Status was checked against repository activity and each project's own artifacts, not
against programme marketing. Where no verifiable artifact exists, that is stated rather
than assumed.

| Mechanism | Verified state | Fit for Conxian dev cycles |
| --- | --- | --- |
| **Optimism Retro Funding** | `ethereum-optimism/Retro-Funding` — "Retro Funding Season Data and Algorithms", last push 2026-02-11. Season data and scoring algorithms published openly. | **Adopt the pattern, not the programme.** Retroactive rounds over already-merged work, with the scoring algorithm published so a contributor can predict their outcome. This is the single best fit for a repository that already records merged work as CU. |
| **Drips** | `drips-network/app` last push 2026-11-23; `drips-network/rpgf` is a full round service (rounds, applications, ballots, results, KYC) on Deno/Postgres with SIWE auth. | Useful for **streaming** and for **running an RPGF round**. It is EVM/SIWE-shaped, so it is a vendor for an EVM client, not a platform dependency (F7). |
| **Octant** | `golemfoundation/octant` last push 2026-08-17. Epoch-based public-goods funding. | Epoch model maps cleanly onto dev cycles. Funding eligibility for Bitcoin-native work is not something this repository can verify, so treat as an external programme a client may apply to. |
| **Gitcoin Allo v2** | `allo-protocol/allo-v2` last push 2025-04-08 — roughly 19 months without a push. | **Do not depend on it.** The quadratic-funding *idea* is fine; the current implementation is not maintained. |
| **Juicebox v3** | `jbx-protocol/juice-contracts-v3` last push 2024-02-19. | Dormant. The "fund and redeem" mechanism is worth reading; do not build on it. |
| **Upfront bounties** | Already codified in `docs/BOUNTY_POLICY.md`; rail disabled (`BOUNTY_PAYOUT_ACTIVE=false`). | Works, but pays before the evidence exists, and is sybil-exposed at the claim boundary. Correct as a *second* mechanism, not the first. |
| **Streaming payouts** | Drips, and Lightning streaming rails already operated in this organisation. | Good for retainers and long cycles. Requires a payer outside the platform (F1). |
| **Bitcoin-native contributor payouts** | Bisq DAO (BSQ) — a working precedent for paying contributors on Bitcoin rails without a foundation. | The closest precedent to the ethos. Mechanism, not vendor. |
| **ALEX vault (existing rail)** | Referenced by `docs/runbooks/MAINTAINER_BOUNTY_RUNBOOK.md`, requires a registered flow and UBI identity. | The only rail this repository already documents end to end. Gated behind all four activation gates. |
| **Stacks Foundation grants** | A programme exists; no verifiable repository or API surface was found to cite. | Owner-coordinated application only. Do not represent it as available. |
| **Retroactive public-goods tooling generally** | — | Only adopt where the scoring is reproducible from public data, because a contributor must be able to check the arithmetic. |

## 5. Dev cycles defined against registered issues

A **dev cycle** is a labelled batch of registered issues, not a calendar period. It has an
entry condition, a fixed issue set, and an exit review. This is what makes a cycle
fundable without a platform-side policy: the scope is the issue set, and the issue set is
public.

| Cycle | Issue set | Entry condition | Exit review |
| --- | --- | --- | --- |
| **C0 — Recognition** | [#1707](https://github.com/Conxian/conxius-platform/issues/1707) family: #1708, #1709, #1710, #1711 | Issues carry acceptance criteria and labels | Merged PRs per issue; CU recognized by category; **no payout** |
| **C1 — First provider** | One observe adapter (#1708 or #1709) plus #1710 | C0 has at least one merged challenge | An adapter passes conformance; capability stays `known` |
| **C2 — Provider onboarding** | #1711 plus a real provider manifest | A provider publishes a taxonomy version (#1712) | Manifest accepted by the gate, or the rejection is recorded |
| **C3 — Community DAO** | #1167 successor plus #1712 decisions | Owner decisions recorded | Governance body exists; platform still relays only |

CU accrues at merge time by category, which means the funding model does not need to
decide *how much a task is worth* — the ledger already does:

| Challenge | Category | Base CU |
| --- | --- | --- |
| #1710 signature verification | `SECURITY_HARDENING` | 12 |
| #1708 Snapshot adapter | `CORE_PROTOCOL_CODE` | 8 |
| #1709 Clarity adapter | `CORE_PROTOCOL_CODE` | 8 |
| #1711 manifest and conformance proof | `PRODUCT_DOCS_RESEARCH` | 4 |

With the 40 CU monthly cap, a single contributor cannot take more than five signature-grade
claims in a month before deferral, which is the anti-concentration guard the spec already
chose.

## 6. Three funding models, compared

| | A. Retroactive pool | B. Upfront bounty per issue | C. Streaming retainer |
| --- | --- | --- | --- |
| Pays for | Merged work | Promised work | Availability over time |
| Evidence at payment | Complete (PR, review, CI, merge) | Partial | None |
| Sybil exposure | Low — payout follows verifiable artifacts | High — claim boundary is a comment | Low, but requires identity upfront |
| Platform role | Display CU and gate status | Display gate status | None |
| Blocked today by | A pool and a ratification | The same four gates, plus a pool | A payer and a maintainer agreement |
| Failure mode | Retroactive rewriting of categories | Paying for work that never merges | Paying for presence |

**Recommendation: A now, B only after the gates, C for long-running maintainers.**

Retroactive funding is the only model that pays exclusively for verified outcomes, and it
is the only one that costs nothing to start: contributors accrue CU today, and the pool `P`
is decided later by whoever owns it. Upfront bounties are not wrong, but they invert the
risk onto the payer before any evidence exists, and the repository's own policy already
says a bounty is not open until acceptance criteria are written.

The pool itself is a community decision, not a platform one. Candidate sources, in order of
how well they fit the ethos: a community-owned sBTC/STX vault; a grant awarded to the
community body; a protocol revenue share once #1167 decides who owns protocol revenue. The
platform observes none of these today, because `governance.treasury-observe` is declared
`unavailable`.

## 7. What the platform may display, and what it may not

| Display | State | Notes |
| --- | --- | --- |
| CU recognition per contributor and category | Available | Existing ledger, pre-activation, non-monetary |
| Payout activation gate status | Available | `GET /api/v1/governance/claims/activation-status`, admin-authenticated, read-only |
| Which issues are in a cycle | Available | Public labels and the issue set |
| Whether a specific issue is funded | **Unavailable** | Would be `governance.treasury-observe`; declared `unavailable`, no provider, no evidence |
| Any pool balance or allocation | **Unavailable** | Prohibited by F1 and F3 |
| Any payout transaction | **Unavailable** | Prohibited by F1 and F2 |

This is the same boundary as governance itself: the platform can say what is *recognized*
and what is *gated*, and it cannot say what is *funded* until a provider supplies evidence
for a capability that is currently declared unavailable.

## 8. Sequenced plan

**Phase 0 — recognition only (available now).** Run C0. Merged challenge work accrues CU.
Nothing is promised and nothing is paid. Gate: the ledger records entries with evidence
and the monthly cap applies.

**Phase 1 — publish the arithmetic.** Before any pool exists, publish the exact scoring a
contributor can expect: category, multipliers, cap and deferral. A contributor must be able
to reproduce their own CU from public artifacts. Gate: a worked example that matches the
ledger byte for byte.

**Phase 2 — ratify a pool and the activation coordinates.** Owner and community decision:
pool size `P`, snapshot height `H_activate`, and the conversion rule. Gate: all four
activation gates true, recorded on the issue, not in a chat.

**Phase 3 — convert at snapshot.** Freeze eligible CU, apply `conversionRate = P /
totalEligibleCuAtSnapshot`, and settle through the documented rail. Gate: post-snapshot
integrity rules hold; disputes are compensating entries, never rewrites.

**Phase 4 — observe funding status.** Only if a provider publishes a governance taxonomy
version and supplies funding evidence may the platform display funding state at all. Gate:
the capability leaves `known` through the normal evidence path, not by assertion.

## 9. Failure modes to design against

1. **Paying for intent.** A bounty claimed before a PR exists transfers risk to the payer
   and invites abandonment. Retroactive funding avoids this by construction.
2. **Category gaming.** A contributor claiming `SECURITY_HARDENING` for routine work. The
   spec's single-primary-category rule and revocation path exist for this; use them.
3. **Retroactive rewriting.** Changing a category after the snapshot destroys trust in the
   arithmetic. The spec forbids it; keep it forbidden.
4. **Pool capture.** A large holder funding a pool to direct work. The defence is
   transparency of the pool and the scoring, not a platform-side rule.
5. **Vendor lock in the rail.** Two of the five mechanisms surveyed are dormant. Any rail
   chosen must be replaceable without touching the ledger.
6. **False funding claims.** A UI that shows a balance or a funded badge without provider
   evidence is worse than showing nothing, because contributors plan around it.
7. **Authority creep.** A platform that pays contributors is a treasury, and a treasury is
   a different organisation. Directive 7 and #1167 keep that boundary where it is.

## 10. Open questions for owners

1. Who owns the pool, and in what legal form? (Community body, foundation, or client-side.)
2. What is `P` for the first conversion, and is it denominated in sBTC, STX or USD?
3. Is a retroactive round annual, per-cycle, or triggered by a gate crossing?
4. Does the community want upfront bounties at all once retroactive funding works?
5. Who publishes the funding evidence that would let `governance.treasury-observe` ever
   leave `unavailable`?

None of these is agent-executable. They are recorded in
[#1712](https://github.com/Conxian/conxius-platform/issues/1712) alongside the governance
decisions they depend on.

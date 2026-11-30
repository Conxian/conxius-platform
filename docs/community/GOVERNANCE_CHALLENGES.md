# Governance Challenges — Community Contribution Ladder

The platform declared a governance provider boundary and then stopped, on purpose.
Everything that remains is either a bounded piece of code or a decision a human must
make. This page is the map so a contributor can pick one up without reading the whole
repository.

Parent tracking issue: [#1707](https://github.com/Conxian/conxius-platform/issues/1707)
Design record: [DAO Integration and Sovereign Governance](../architecture/DAO_INTEGRATION_AND_SOVEREIGN_GOVERNANCE_2026.md)
Funding model for these cycles: [Community Funding and Dev Cycles](../architecture/COMMUNITY_FUNDING_AND_DEV_CYCLES_2026.md)

## The ladder

| Issue | Challenge | Size | Labels | Why it matters |
| --- | --- | --- | --- | --- |
| [#1710](https://github.com/Conxian/conxius-platform/issues/1710) | Verify governance action signatures | Medium | `help wanted`, `priority:P1`, `Security` | The envelope currently checks that a signature *exists*, not that it is valid. This is the one gap that makes a "binding" action meaningless. |
| [#1708](https://github.com/Conxian/conxius-platform/issues/1708) | Read-only Snapshot observe adapter | Medium | `help wanted`, `priority:P2` | Proves the adapter shape against the easiest provider. Never promotable (EVM-only), which is correct and expected. |
| [#1709](https://github.com/Conxian/conxius-platform/issues/1709) | Read-only Clarity observe adapter | Medium | `help wanted`, `priority:P2`, `smart-contracts` | The only Bitcoin-anchored path that can ever be promoted under `bitcoin-l1` scope. |
| [#1711](https://github.com/Conxian/conxius-platform/issues/1711) | Governance provider manifest example and conformance proof | Small | `good first issue`, `documentation` | Lets a provider owner publish without reading platform source, and proves the gate still fails closed. |
| [#1712](https://github.com/Conxian/conxius-platform/issues/1712) | Owner decisions: taxonomy version, anchoring, community DAO ownership | — | `research`, **not code-completable** | Nothing above can leave `known` until these are answered. |

Start with #1711 if you want a first contribution. Start with #1710 if you want the most
valuable one.

## Provider slots — how a provider wins one

The platform bounds plurality at **3–5 governance provider slots**
(`platform/governance-provider-slots.json`, enforced by
`scripts/verify_governance_provider_slots.py`). A slot is a platform architecture bound,
not a policy: the platform never ranks providers and never picks a winner.

To take a slot, a provider needs all four of the following, recorded on the registry:

1. **Conformance** — the governance conformance suite passes. The suite is not built yet;
   building it is part of #1710 and #1711. Until then no slot can legitimately be assigned.
2. **A pinned taxonomy version** — today `provider-taxonomy.lock.json` pins none, so the
   verifier fails the build on any non-vacant slot. This is the intended state.
3. **A published manifest** under `platform/provider-manifests/` (see #1711).
4. **A recorded selection** — `recordedBy`, an `https` reference and a timestamp, recorded
   by a community or owner role. The verifier checks the reference exists, not that the
   choice was right.

A slot returns to `vacant` on conformance failure, an unresolved dispute, a withdrawn
taxonomy version, or silence for the agreed window. Revocation is recorded, never silent.

## Rules that apply to every challenge

These are not style preferences. Each one is enforced by a gate or a schema, and a PR
that breaks one cannot merge.

1. **No policy defaults.** Quorum, voting weight, delegation, thresholds and proposal
   templates are client inputs. `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md:29`
   prohibits DAO policy in this platform, and a default *is* policy.
2. **No custody, no keys, no execution.** `custody` is `const: false` in the provider
   manifest schema, `governance.proposal-execute` is declared `unavailable`, and
   `verify_platform_economy.py` fails the build on forbidden tokens under `platform/**`.
3. **No vendor SDK.** Providers publish manifests; the platform speaks HTTP/JSON or chain
   RPC. A vendor library inside the dashboard re-couples the platform to that vendor's
   release cadence.
4. **Fail closed with a named reason.** A missing, stale or malformed observation is
   `unavailable` with a specific reason string. Never an empty list, never "no proposals".
5. **No network in tests.** Checked-in fixtures only.
6. **No private keys anywhere**, including fixtures. A signature verifies without the
   private key, so commit the public key, the payload and the signature.

## How a challenge gets accepted

1. Comment with your approach before writing code, so two contributors do not collide.
   For #1710 the canonicalisation format must be agreed on the issue first, because two
   incompatible signed formats would be worse than none.
2. Open a PR against `dev` with tests. The gates that must pass are listed on each issue.
3. First valid merged submission wins; duplicates are not paid.
4. Acceptance requires a merged PR that satisfies the issue's acceptance list and passes
   CI. Nothing is accepted on a comment alone.

## Funding status — read this before you start

Bounty payouts are **disabled in production**: `BOUNTY_PAYOUT_ACTIVE=false`, and the
activation gates in `evaluateActivationGates()` are not all satisfied. These challenges are
therefore `help wanted` contributions, **not** funded bounties, and no bounty label has
been applied to any of them.

What you do accrue is recognition: merged work against a registered issue is eligible for
Claim Units under the
[Contributor Claim Ledger policy](../../openspec/specs/contributor-claim-ledger-policy.spec.md)
— `SECURITY_HARDENING` 12, `CORE_PROTOCOL_CODE` 8, `RELIABILITY_OPS` 6,
`PRODUCT_DOCS_RESEARCH` 4, `COMMUNITY_ENABLEMENT` 3 base CU — capped at 40 CU per UTC
month before activation. Pre-activation CU is recognition-only and carries no monetary
claim. See the [funding model](../architecture/COMMUNITY_FUNDING_AND_DEV_CYCLES_2026.md)
for what has to be true before that changes.

## What we will not accept, even if it works

- A "governance hub" that normalises several vendors into one platform-side policy engine.
- A default governance provider, or a fallback that renders something when no provider is
  bound.
- A UI that shows a tally without saying which provider produced it and when.
- A quorum, weight or threshold constant, however well documented.
- Any route that moves, holds or signs for funds.

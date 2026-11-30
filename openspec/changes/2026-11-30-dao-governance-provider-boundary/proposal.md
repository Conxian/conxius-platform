# DAO Governance Provider Boundary

## Problem

Clients are asking which DAO system to run. The platform cannot answer with a vendor,
because three of its own contracts already decide the shape of the answer and none of
them has a governance representation:

- `platform/provider-capability-manifest.schema.json` pins `provider.id` to
  `gateway | nexus | core | sdk`. A governance provider cannot publish a conforming
  manifest at all.
- `schemas/capabilities.json` declares 16 capabilities and none is governance. The
  string `governance` does not appear in the registry, so the `/capabilities` page
  cannot show a governance row in any lifecycle state.
- `docs/architecture/UPGRADE_ALIGNMENT_CONTRACT_2026.md:29` forbids DAO policy in the
  platform, and `scripts/verify_capabilities_catalog.py:111` forces a
  non-Bitcoin-rooted capability to `unavailable` or `historical` under `bitcoin-l1`
  scope. Together they mean an EVM-only DAO can never be promoted here, and the
  platform must never hold a quorum or voting-weight default.

Meanwhile the only end-user voting surface is `/frames/vote`, which hardcodes the
proposal id `conxian-sbtc-yield-policy`, counts one vote per Farcaster FID, verifies no
signature (`payload.trustedData` is typed and ignored), persists to a local JSON file,
and binds the result to nothing. It solicits votes on a yield policy that
`PLATFORM_ECONOMY_POLICY_2026.md` prohibits the platform from owning.

## Change

| Surface | Change |
| --- | --- |
| `platform/provider-capability-manifest.schema.json` | Add `governance` to the `provider.id` enum. Additive; no other field changes. |
| `platform/provider-taxonomy.lock.json` | Add a `governance` entry with an empty `acceptedTaxonomyVersions`, so every governance manifest fails closed until an owner publishes a version. |
| `schemas/capabilities.json` | Declare nine governance capabilities: six `known`, three `unavailable` (`governance.execute` and the two treasury rows) with a note naming the provider-owned boundary. |
| `platform/neutral-governance-action.schema.json` | New. Signed, expiring, idempotent governance action with a `proposalDigest` and an `anchor` (`family`, `height`). |
| `scripts/validate_neutral_governance_action.test.ts` | New. Rejection fixtures mirroring `validate_neutral_m2m_intent.test.ts`. |
| `services/admin-dashboard/src/lib/sidl/*` | Remove the hardcoded yield-policy proposal. The frame renders an `unavailable` state until a governance provider is configured. |
| `docs/architecture/DAO_INTEGRATION_AND_SOVEREIGN_GOVERNANCE_2026.md` | New. Vendor assessment, layer model, taxonomy, sequencing. |

## Behaviour

Governance capability ids follow the manifest regex and carry `custody: false`.
`governance.execute` and the treasury rows are declared `unavailable` with a note that
execution and custody are provider-owned; they cannot be promoted by declaration.

A governance action is only displayable as binding when it carries a provider identity,
a `proposalDigest`, a signature, and an `anchor`. A record with no anchor is
`unavailable`, not "passed".

The `/frames/vote` surface must not present a proposal the platform has no authority to
own. With no governance provider configured it reports `unavailable` and a reason,
consistent with the existing fail-closed rule that unknown state is never healthy.

## Boundaries preserved

No custody, signing, treasury routing, quorum default, voting-weight default, or
protocol execution is added. The platform relays signed client intent and displays
provider evidence. Governance parameters remain client-owned inputs per
`PLATFORM_ECONOMY_POLICY_2026.md` and the Upgrade Alignment Contract.

Protocol ownership remains deferred to #1167. This change adds no authority to the
platform; it adds a class of provider the platform is allowed to observe.

## Acceptance

- `pnpm check:capabilities-catalog` passes with the governance capabilities declared,
  of which six are `known` and three `unavailable`, and `productionSupportedCount`
  stays 0.
- `pnpm check:provider-capabilities` rejects a manifest declaring
  `provider.id: governance` with a taxonomy version absent from the lock file.
- `pnpm test:neutral-governance-action` rejects a replayed nonce, an expired
  `expiresAt`, a missing `anchor`, and a mismatched `proposalDigest`.
- `/frames/vote` returns a typed `unavailable` render and records no vote when no
  governance provider is configured.
- `/capabilities` renders the governance rows at `known` and `unavailable`, never as
  healthy or production-supported.

## Deferred to owners

Provider taxonomy publication for the `governance` class, actor signature verification
(the same gap as G-77), and the anchoring policy decision (Stacks height versus Bitcoin
L1 anchor for governance records specifically) are owner-side.

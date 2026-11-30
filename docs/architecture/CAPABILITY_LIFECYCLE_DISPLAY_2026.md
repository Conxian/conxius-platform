# Capability Lifecycle Display — 2026

> **Status:** active. Implements the presentation half of
> [#1426](https://github.com/Conxian/conxius-platform/issues/1426) and
> [#1450](https://github.com/Conxian/conxius-platform/issues/1450).
> Contract: [`PROVIDER_CAPABILITY_MANIFEST_CONTRACT_2026.md`](./PROVIDER_CAPABILITY_MANIFEST_CONTRACT_2026.md).

## The problem this solves

A control plane that lists capabilities cannot distinguish four very different
claims:

| Claim | What it actually means |
| --- | --- |
| A taxonomy mentions it | The name exists |
| A binding is configured | Somebody typed a URL |
| The provider registered at runtime | Something answered once |
| Independent evidence accepted it | It may be relied on |

Collapsing these into "available" is how a control plane starts lying. Before this
change the platform had no representation of the four states at all: the only
provider surface (`live-provider-status.ts`) reports *liveness*
(`reachable`, `rate-limited`, `degraded`, `unavailable`, `not-configured`), which is
a connectivity fact, not a capability fact.

## Where it lives

| Layer | File | Responsibility |
| --- | --- | --- |
| Rules | `services/admin-dashboard/src/lib/capability-disposition.ts` | Resolve a claim to exactly one lifecycle state, with a reason for every downgrade |
| Mapping | `services/admin-dashboard/src/lib/capability-registry.ts` | Turn `schemas/capabilities.json` into claims; fail closed if unreadable |
| Display | `services/admin-dashboard/src/app/capabilities/page.tsx` | Render states separately, never merged |
| CI | `scripts/verify_provider_capabilities.py` | Reject invalid manifests before they reach the UI |
| CI | `scripts/verify_capabilities_catalog.py` | Keep the static registry honest |
| CI | `scripts/verify_service_catalog.py` | Require capability relationships to resolve |

## Lifecycle states

| State | Requirement | Promotion blocked by |
| --- | --- | --- |
| `production-supported` | All five evidence dimensions `evidenced`, at least one reference, and a fresh observation timestamp | Any missing dimension, no reference, unknown or stale timestamp |
| `healthy` | `implementation` and `integration` evidenced | Missing either dimension |
| `configured` | A binding exists | Nothing — but it is explicitly not health |
| `known` | Present in the taxonomy | Nothing further claimed |
| `unavailable` | Refused, with a stated reason | — |
| `historical` | Owned by an archived repository | — |

`healthy` is deliberately **not** a step below `production-supported` on the same
ladder. The UI states it plainly: *"Health is not production support. Independent
evidence is still required."*

## Fail-closed rules

Each of these downgrades a claim to `unavailable` and records why:

| Rule | Reason recorded |
| --- | --- |
| `aggregateOnly: true` | A provider-wide total is not a capability |
| `custody: true` | The platform routes and never holds funds or keys |
| Non-Bitcoin-rooted claim under `bitcoin-l1` scope | Scope violation |
| Stale evidence beyond its own freshness bound | The evidence no longer supports the claim |
| Evidence claimed with no reference | The claim cannot be checked |
| `production-supported` missing a dimension | Names the missing dimensions |
| `healthy` missing implementation or integration | Names the missing dimensions |

## Row count is not capability count

The acceptance criterion *"70 SDK evidence rows cannot render as 70 chain
connections"* is enforced in two places:

1. **Contract:** `verify_provider_capabilities.py` rejects `aggregateOnly` rows and
   requires a unique namespaced `capabilityId` per capability.
2. **Display:** `resolveClaims()` collapses repeated rows for the same
   `capabilityId` into one disposition and reports `collapsedRows`. A duplicate can
   never upgrade a claim — the weaker state wins, regardless of input order.

The page prints the collapsed count so the collapse is visible rather than silent.

## Bitcoin-rooted boundary

`registryStatus.scope` declares `bitcoin-l1`. Each disposition declares
`bitcoinRooted` explicitly — it is never inferred from an owner name.
`verify_capabilities_catalog.py` fails if a non-Bitcoin-rooted record is
`known`, `configured`, `healthy`, or `production-supported` under `bitcoin-l1`
scope; only `unavailable` and `historical` are permitted.

The page counts Bitcoin-rooted and universal-chain capabilities separately, so the
boundary is visible without reading the JSON.

## Current measured state

Rendered from the checked-in registry:

```
16 capabilities declared
0 production-supported
14 Bitcoin-rooted, 2 universal-chain
0 stale
Known 5 · Unavailable 2 · Historical 9
```

Zero production support is the correct result. No provider has published a pinned
taxonomy version, so every manifest fails closed. See
`platform/provider-manifests/README.md`.

## Service catalog relationships

Each service declares what it implements and the gates that govern change:

```json
"capabilityRelationships": {
  "capabilities": ["platform.monitor-control"],
  "upgradeGates": ["lifecycle-control", "admin-api-auth"],
  "rollbackGates": ["compose-image-pin", "health-probe"]
}
```

`verify_service_catalog.py` requires the block, requires non-empty gate lists, and
**fails if a referenced capability does not resolve to a registry record**. A
service cannot claim a capability the registry does not declare.

A relationship is a declaration of intent. It never promotes a capability to
`healthy` or `production-supported`; that still requires the owning provider's
bound evidence.

## What this cannot do

- **Signature authentication is not implemented.** The validator checks a signature
  is present and well-formed. It does not authenticate it.
- **Evidence references are not fetched or verified.** Presence is checked; support
  is not.
- **No provider taxonomy is pinned**, so no manifest is accepted today.
- **Nothing here authorizes an operation.** Displaying a capability does not permit
  signing, custody, routing side effects, or deployment.

## Tests

| Suite | Count | Covers |
| --- | --- | --- |
| `capabilityDisposition.test.ts` | 26 | Every state, every refusal rule, row collapsing, ordering |
| `capabilityRegistry.test.ts` | 12 | Namespacing, rooting, rejection of malformed records, fail-closed loader, the checked-in registry |
| `validate_provider_capabilities.test.ts` | 22 | Contract rejections (10 classes) |

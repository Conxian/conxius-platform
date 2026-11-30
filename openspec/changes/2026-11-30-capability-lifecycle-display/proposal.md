# Capability Lifecycle Display

## Problem

Issues #1426 and #1450 require the control plane to "display known vs configured vs
healthy vs production-supported separately". The platform had no representation of
those four states. The only provider surface reports *liveness*
(`reachable`, `rate-limited`, `degraded`, `unavailable`, `not-configured`), which is a
connectivity fact, not a capability fact. `schemas/capabilities.json` was a static
file no page read.

Two consequences followed. A capability could appear available because a record
existed, and a provider could turn N evidence rows into N apparent capabilities.

## Change

| Surface | Change |
| --- | --- |
| `lib/capability-disposition.ts` | New. Resolves a claim to exactly one lifecycle state with a stated reason for every downgrade |
| `lib/capability-registry.ts` | New. Maps the static registry to claims; fails closed when unreadable |
| `app/capabilities/page.tsx` | New route. Renders states separately, never merged |
| `app/layout.tsx` | Adds the Capabilities navigation entry |
| `schemas/capabilities.json` | Declares `bitcoinRooted` per disposition and `registryStatus.scope` |
| `platform/services.catalog.json` | Adds `capabilityRelationships` with upgrade and rollback gates |
| `scripts/verify_service_catalog.py` | Requires relationships and rejects unresolvable capability references |
| `scripts/verify_capabilities_catalog.py` | Requires `bitcoinRooted`; enforces the Bitcoin-rooted boundary |

## Behaviour

`production-supported` requires all five evidence dimensions `evidenced`, at least one
reference, and a fresh observation timestamp. Anything less is downgraded with a named
reason. `healthy` requires implementation and integration evidence and is presented as
explicitly distinct from production support.

Repeated rows for one `capabilityId` collapse into a single disposition, and a duplicate
can never upgrade a claim: the weaker state wins regardless of input order.

## Boundaries preserved

No custody, signing, treasury, pricing, yield, or protocol execution is added.
Displaying a capability authorizes nothing. The platform still routes and never holds
funds or keys.

Signature authentication, evidence fetching, provider taxonomy publication, and
operation authorization remain unimplemented and are documented as unavailable.

## Acceptance

- 38 new tests (26 disposition, 12 registry), 544 total, zero failures.
- `/capabilities` renders HTTP 200 with 16 capabilities, 0 production-supported,
  14 Bitcoin-rooted, 2 universal-chain.
- `verify_service_catalog` rejects a fabricated capability reference and an empty gate list.

## Deferred to owners

Provider taxonomy publication, signature authentication, and evidence-reference
verification are owned by the Gateway and Nexus repositories. Until they publish a
pinned taxonomy version, every manifest fails closed and the platform reports zero
production-supported capabilities.

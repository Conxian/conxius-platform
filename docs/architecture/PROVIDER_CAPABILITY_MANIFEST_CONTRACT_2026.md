# Provider Capability Manifest Contract (2026)

**Status:** Implemented contract, fail-closed. Resolves the schema, validator,
lifecycle-gate, and catalog-reconciliation acceptance criteria of
[#1426](https://github.com/Conxian/conxius-platform/issues/1426) and
[#1450](https://github.com/Conxian/conxius-platform/issues/1450).

**Scope:** How the platform decides which provider capabilities it may display
and orchestrate. The platform routes and orchestrates. It never holds funds,
keys, user data, or protocol economics.

---

## 1. The problem this contract solves

Before this contract, three surfaces disagreed about what the platform could do:

| Surface | Claimed |
|---|---|
| `schemas/capabilities.json` | A "Platform–Orbit Capability Registry" with nine Orbit-owned capabilities |
| `platform/services.catalog.json` | Orbit as an archived compatibility reference |
| `docs/architecture/ORBIT_CLI_CONTRACT.md` | Orbit as an active CLI surface |

Nothing distinguished *declared* from *configured* from *healthy* from
*production-supported*. A capability could be listed as available purely because
a record existed. Code presence and unit tests read as availability.

The contract replaces that ambiguity with four explicit lifecycle states and a
validator that refuses every claim it cannot substantiate.

---

## 2. Lifecycle states

Every capability carries exactly one state. States are strictly ordered: a
capability may not skip a lower state.

| State | Meaning | What it proves |
|---|---|---|
| `known` | Present in the provider's pinned taxonomy | A vocabulary agreement exists |
| `configured` | The platform holds a binding for it | Configuration exists |
| `healthy` | The provider reports runtime registration | The provider answered recently |
| `production-supported` | Independent evidence accepted | All five evidence dimensions are `evidenced` with references |

Only `production-supported` may be presented to an operator as available. Every
other state renders as unavailable, with the state named.

`historical` and `unavailable` are used by the static catalog
(`schemas/capabilities.json`) for archived and product-owned records. They are
not promotable states.

---

## 3. Manifest structure

A provider publishes a signed manifest. The schema is
[`platform/provider-capability-manifest.schema.json`](../../platform/provider-capability-manifest.schema.json).

```
schemaVersion   conxian.provider-capability-manifest.v1
provider        { id, repository, sourceCommit, taxonomyVersion, observedAt }
scope           bitcoin-l1 | universal-chain
binding         { capabilityDigest, trustRoot }
signature       { keyId, algorithm, signature }
capabilities[]  per-capability claims
```

Each capability declares `capabilityId`, `lifecycleState`, `ownerRepository`,
`operationClasses`, `bitcoinRooted`, `aggregateOnly`, `custody`,
`evidenceObservedAt`, `maxEvidenceAgeSeconds`, and a five-dimension `evidence`
record: `api`, `implementation`, `integration`, `independentReview`,
`productionSupport`, plus `references`.

### Binding

`binding.capabilityDigest` is a sha256 over the canonicalised capability list
(sorted by `capabilityId`, sorted keys, no whitespace). Editing any capability
without recomputing the digest invalidates the manifest. This is what makes the
signature meaningful: the signature covers a manifest whose contents are pinned.

### Freshness

`evidenceObservedAt` plus `maxEvidenceAgeSeconds` bound how old evidence may be.
Evidence older than the bound is rejected. A capability cannot be kept
permanently "healthy" by never re-observing it.

---

## 4. What the validator rejects

`scripts/verify_provider_capabilities.py` fails closed on:

| Rejection | Reason |
|---|---|
| Unknown or missing top-level field | The contract is closed; silent additions are not tolerated |
| Unpinned `taxonomyVersion` | Cross-repository contract drift |
| Provider/repository mismatch | A provider cannot claim another provider's repository |
| Missing signature | Unsigned manifests are rejected |
| `aggregateOnly: true` | An aggregate total is not a capability |
| `custody: true` | The platform never holds funds or keys |
| Duplicate `capabilityId` | Duplicate rows collapse many evidence rows into one capability |
| `production-supported` without all five evidence dimensions | The central rule: no evidence, no production claim |
| `healthy` without implementation and integration evidence | Health alone is not capability |
| Evidence without references | A claim without a citation is not evidence |
| Stale evidence | Freshness bound exceeded |
| `bitcoinRooted: false` under `scope: bitcoin-l1` | Scope and per-capability claims must agree |
| Digest mismatch | The manifest was edited after binding |
| Evidence timestamp in the future | Impossible observation |

The validator prints the specific reason for each rejection. Generic failures are
not acceptable, because an operator must be able to act on the message.

---

## 5. Where manifests live

`platform/provider-manifests/` is the drop point, validated by the lifecycle
gate. It is intentionally empty.

The taxonomy lock
([`platform/provider-taxonomy.lock.json`](../../platform/provider-taxonomy.lock.json))
pins no versions, because no provider owner has published one. Every manifest is
therefore rejected as drift, and the platform reports zero production-supported
capabilities.

That is the correct fail-closed outcome. It is not a defect, and it must not be
"fixed" by inventing a taxonomy version. Enabling a provider requires its owner
to publish a version and the platform owner to add that exact version to the
lock.

---

## 6. Static catalog reconciliation

`schemas/capabilities.json` is now titled *Conxian Capability Registry*, not a
Platform–Orbit contract. Every record carries a `disposition`:

| Field | Purpose |
|---|---|
| `lifecycleState` | One of the six states |
| `ownerRepository` | The surface that owns the capability |
| `productionSupported` | Boolean; must agree with the state |
| `evidence` | `none`, `declaration-only`, `code-presence`, `provider-manifest`, `independent-review` |
| `evidenceRefs` | Citations; required for the last two classes |
| `note` | What is unavailable, stated plainly |

Current disposition of the sixteen records: five `known` platform declarations,
nine `historical` Orbit records, two `unavailable` market records, and zero
production-supported.

`scripts/verify_capabilities_catalog.py` enforces this and additionally refuses:

- a production claim without evidence references
- a production claim from an archived repository
- an archived owner presented as anything other than `historical` or `unavailable`
- an evidence class of `provider-manifest` or `independent-review` without references
- a registry title that presents Orbit as an active platform surface
- a `productionSupportedCount` that disagrees with the records

---

## 7. Bitcoin-rooted and universal-chain boundary

`scope` is explicit per manifest. Under `scope: bitcoin-l1`, every capability
must declare `bitcoinRooted: true`. A provider that routes universal chains
declares `scope: universal-chain` and marks each capability individually.

This is what stops the "70 SDK evidence rows" reading as "70 chain
connections": capability ids are namespaced and unique, aggregate rows are
rejected outright, and each row carries its own evidence and rooting claim.

---

## 8. What is still unavailable

Stated plainly, so nothing here is read as broader than it is:

- **Signature verification is not implemented.** The validator checks that a
  signature is present and well-formed. It does not authenticate it. Signature
  authentication requires provider key distribution and is provider-owned.
- **Evidence references are not fetched or verified.** The validator checks that
  references exist. It does not confirm they support the claim.
- **No provider taxonomy is pinned**, so no manifest is accepted today.
- **Independent acceptance remains a human decision.** A manifest that passes
  every structural rule is structurally sound, not independently accepted.

---

## 9. Verification

| Command | Checks |
|---|---|
| `pnpm run check:provider-capabilities` | Manifests in the drop point against the live taxonomy |
| `pnpm run check:capabilities-catalog` | Static registry dispositions and claims |
| `pnpm run check:repository-references` | Archived repositories excluded from active configuration |
| `pnpm run test:provider-capabilities` | 22 contract tests, including 10 rejection fixtures |

All four run inside `pnpm run check:lifecycle-control` and therefore in CI.

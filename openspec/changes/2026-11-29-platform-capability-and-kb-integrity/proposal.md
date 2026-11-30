# Platform capability contract and knowledge-base integrity

Owners: Platform #1426 / #1450. Organization alignment audit 2026-11-29.

## Problem

Three defects made platform capability claims unreliable:

1. **No declared-capability contract.** Runtime ingestion of Gateway/Nexus
   registration manifests existed (`provider-registration.ts`), but nothing
   validated a provider's *declared* capability set. There was no schema, no
   fixtures, no cross-repository drift check, and no way to distinguish a
   declared capability from a production-supported one. `schemas/capabilities.json`
   was titled "Platform-Orbit Capability Registry", carried nine Orbit-owned
   records with no lifecycle disposition, and sat beside a service catalog that
   correctly called Orbit archived.
2. **The self-evolving knowledge base silently corrupted itself.** A malformed
   entry using `type`/`confidenceScore` instead of `category`/`confidence` turned
   every `avgConfidence` computation into `NaN`, which serialised to `null` and
   read as "no data". Repeated detection runs appended rather than superseded, so
   twenty stale duplicates asserted the same claims with different numbers
   (40 tests / 180 files / 22.2% "coverage" alongside the real 58 / 218 / 26.6%).
   The API-auth pattern detector hardcoded `const hasAuthPattern = true` and
   never inspected a single route file.
3. **The organization model had drifted from reality.** `Conxian/Conxian` and
   `Conxian/conxian_ui` were listed as active repositories and resolve to HTTP
   404. `Conxian/conxian.github.io` was listed `active` while GitHub reports
   `archived: true`. Two live repositories were missing. The verifier only
   checked `services[]`, so none of this could fail CI.

## Change

**Capability contract.** Added `platform/provider-capability-manifest.schema.json`
(JSON Schema 2020-12, closed objects), `platform/provider-taxonomy.lock.json`
(pinned provider taxonomy versions), `platform/provider-manifests/` as the drop
point, and `scripts/verify_provider_capabilities.py`, which fails closed on
unpinned taxonomy, unsigned or unbound manifests, aggregate-only rows, custody
claims, duplicate capability ids, cross-provider ownership, stale evidence, and
production claims lacking any of the five evidence dimensions.

**Catalog reconciliation.** Replaced the Platform-Orbit registry with the Conxian
Capability Registry. Every record now carries a `disposition` with lifecycle
state, owner repository, evidence class, evidence references, and a plain note.
Orbit records are `historical`; market records are `unavailable`; five platform
records are `known`. Zero are production-supported. Added
`scripts/verify_capabilities_catalog.py` to keep it that way.

**Organization model.** Corrected `platform/services.catalog.json` against the
live organization listing and extended `scripts/verify_repository_references.py`
to reconcile `organizationRepositories`, including service-owner coverage and
archived-state agreement with `platform/repository-references.json`.

**Knowledge-base integrity.** Added structural validation with quarantine,
supersession-based compaction, real route-file auth detection, honest
test-file-ratio reporting in place of a fabricated coverage figure, and section
resolution against `AGENTS.md` so proposals diff against the document rather than
hardcoded strings. Added `check:knowledge-store` to the lifecycle gate.

## Acceptance

- `check:provider-capabilities`, `check:capabilities-catalog`,
  `check:repository-references`, and `check:knowledge-store` all run inside
  `check:lifecycle-control` and therefore in CI.
- 22 contract tests cover two accepted manifests and ten rejection classes, each
  asserting a specific reason rather than a generic failure.
- 16 knowledge-store tests cover quarantine, supersession, and real detection.
- The knowledge store drops from 28 entries to 7 with no duplicates and no
  quarantine; `avgConfidence` moves from `null` to `0.933`.
- No provider taxonomy is invented. The lock pins nothing, so every manifest is
  rejected and the platform reports zero production-supported capabilities. That
  is the correct fail-closed result.

## Boundaries preserved

No custody, signing, treasury, pricing, yield, or protocol execution was added.
The economy boundary scanner still passes; its allowlist gained one entry for the
manifest schema, which declares `"custody": {"const": false}` as a prohibition
that `verify_provider_capabilities.py` actively enforces. No provider resource,
credential, or service-level commitment changed. Signature authentication and
evidence verification remain unimplemented and are documented as unavailable.

## Deferred to owners

Provider taxonomy publication, signature key distribution, independent evidence
acceptance, and every organization-wide governance item recorded in
`docs/audits/2026-11-29-organization-alignment-audit.md`.

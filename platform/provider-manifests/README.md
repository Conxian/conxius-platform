# Provider capability manifests (drop point)

Manifests placed here are validated by `scripts/verify_provider_capabilities.py`
and gated in `scripts/ci/run-lifecycle-control-gates.sh`.

## Naming

`<provider>.manifest.json`, for example `gateway.manifest.json`.

## Before a manifest is accepted

1. The provider owner publishes a taxonomy version, and that exact version is
   added to `platform/provider-taxonomy.lock.json`. Until then every manifest is
   rejected as cross-repository contract drift.
2. The manifest is signed, and `binding.capabilityDigest` matches the canonical
   digest of its capability list.
3. Every `production-supported` capability carries `evidenced` on all five
   evidence dimensions with at least one reference.

## What acceptance does not mean

Acceptance proves the manifest is structurally valid, bound, fresh, and
internally consistent. It does not authenticate the signature, verify the
referenced evidence, or authorize any operation. Those are provider-owned
concerns and independent review steps.

## Current state

This directory is intentionally empty. No provider owner has published a pinned
taxonomy, so the platform reports no production-supported capability. That is
the correct fail-closed result, not a defect.

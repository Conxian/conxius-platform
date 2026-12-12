# Release checklist

`release/checklist.json` is the machine-readable gate for the release cycle. It
ties docs, changelog, version manifests, tests, security scans, SBOM/provenance,
attestations, Sigstore bundles, promotion evidence, rollback, and post-release
verification into one reviewable artifact.

## Flow

1. **Prepare**: run **Actions → Release Preparation** with the target version.
   It generates `CHANGELOG.md`, `release-notes.md`, and `release/checklist.json`
   with the recommended SemVer bump.
2. **Complete**: fill in the checklist on the release PR. Every required field
   must be true or carry a reason; breaking changes require a migration guide.
3. **Promote**: `dev → staged` is automatic. `staged → main` is blocked by
   `auto-promotion.yml` when the version is new and the checklist is missing or
   invalid.
4. **Release**: push an annotated `vX.Y.Z` tag on `main`. `release.yml` validates
   the checklist, generates notes, builds the SBOM, signs it with Sigstore,
   writes `release-manifest.json`, publishes the release, and verifies the
   assets.

## Validate locally

```bash
python3 scripts/verify_release_checklist.py \
  --repo-root . \
  --checklist release/checklist.json \
  --version 0.3.0
```

Start from [`checklist.example.json`](./checklist.example.json). The example is
not the live checklist; `release/checklist.json` is created per release by the
preparation workflow.

## Breaking changes

`scripts/release_notes.py --bump` detects `!` and `BREAKING CHANGE:` commits.
When breaking changes exist, the checklist must set `breaking_changes: true`,
provide a `migration_guide`, and use at least a minor bump before `1.0` (a major
bump after `1.0`).

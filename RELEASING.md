# Releasing

This repository uses **Semantic Versioning** with Git tags and GitHub Releases.

This repository currently does **not** publish packages to npm. Releases are managed as Git tags plus GitHub Releases.

- Version tag format: `vX.Y.Z` (**annotated tags only**)
- Changelog: [`CHANGELOG.md`](./CHANGELOG.md) (Keep a Changelog format)
- Release checklist template: [`docs/runbooks/RELEASE_CHECKLIST_TEMPLATE.md`](./docs/runbooks/RELEASE_CHECKLIST_TEMPLATE.md)
- Release discipline: [`.github/RELEASE_HYGIENE.md`](./.github/RELEASE_HYGIENE.md)

## When to release

Create a release when user-facing behavior, platform operations, security posture, or integration contracts change in a way that should be pinned to an immutable reference.

## Streamlined release cycle (2026-12-12)

The release cycle is one path with one machine-readable checklist:

```
feature/* -> dev -> staged -> main -> vX.Y.Z tag -> GitHub Release
```

1. **Prepare.** Run **Actions -> Release Preparation** with the target version.
   It generates `CHANGELOG.md`, `release-notes.md`, and `release/checklist.json`
   (recommended SemVer bump from conventional commits) and opens a PR.
2. **Complete.** Fill every required item in `release/checklist.json`. Breaking
   changes (`!` or `BREAKING CHANGE:`) require `breaking_changes: true` and a
   migration guide.
3. **Promote.** `dev -> staged` is automatic. `staged -> main` is blocked by
   `auto-promotion.yml` when the version is new and the checklist is missing or
   invalid.
4. **Release.** Push an annotated `vX.Y.Z` tag on `main`. `release.yml` validates
   the checklist, generates release notes, builds the SBOM, signs it with
   Sigstore keyless, writes `release-manifest.json`, publishes the release with
   all evidence, and runs post-release verification.

Validate locally:

```bash
python3 scripts/verify_release_checklist.py \
  --repo-root . --checklist release/checklist.json --version X.Y.Z
```

See [`release/README.md`](./release/README.md) and
[`docs/runbooks/ROLLBACK.md`](./docs/runbooks/ROLLBACK.md).

The gate is strict by default. It rejects placeholder owners, zero SHAs, future
dates, missing CodeQL/commit-signature evidence, unverifiable attestations, and
a soak below the required minimum: 12h standard, 24h for security/release
control or breaking changes, 48h for contracts/trust roots, measured on the
exact staged-entry merge commit.
`Required Checks` blocks merging while any check is pending and fails after 40
minutes, so hanging tests cannot merge.

## Minimum public-repo release workflow

### Automated changelog preparation (recommended)

Use the **Release Preparation** workflow to auto-generate the CHANGELOG.md
section from conventional commits:

1. Go to **Actions → Release Preparation → Run workflow**.
2. Enter the version number (e.g. `0.3.0`).
3. The workflow generates the changelog section and opens a PR.
4. Review the PR, adjust entries as needed, and merge.

After the prep PR is merged, the standard tag-and-release flow applies:

### Manual changelog + tag flow

1. **Prepare a release PR.**
   - Move items from `## [Unreleased]` into `## [X.Y.Z] - YYYY-MM-DD` in `CHANGELOG.md`.
   - Keep `## [Unreleased]` present for subsequent work.
   - Complete `release/checklist.json` and run `scripts/verify_release_checklist.py`.
   - Add concise release notes in the PR (highlights, breaking changes if any, and operator/security impacts).
   - Complete minimum quality gates: required PR checks for `main`, required review approvals, and merge readiness.
2. **Merge the release PR to `main`.**
3. **Create and push an annotated SemVer tag from the merged release commit.**

```bash
git checkout main
git pull --ff-only
git tag -a vX.Y.Z -m "vX.Y.Z"
git push origin vX.Y.Z
```

4. **Verify the tag-triggered workflow** ([`.github/workflows/release.yml`](./.github/workflows/release.yml)) **succeeds.**
   - Validates tag format (`vX.Y.Z`).
   - Verifies the tagged commit is contained in `origin/main`.
   - Validates `.env.production.schema` for production-safe defaults.
   - Verifies `CHANGELOG.md` contains matching `## [X.Y.Z]` section.
   - Creates the GitHub Release.
5. **Finalize release notes on the GitHub Release.**
   - Ensure notes match the changelog section and include any upgrade/migration callouts.

Use [`docs/runbooks/RELEASE_CHECKLIST_TEMPLATE.md`](./docs/runbooks/RELEASE_CHECKLIST_TEMPLATE.md) as the copy/paste checklist for each release PR/tag.

## Cross-repository release discipline

For chain-specific deployment/operator repositories (including Conxius Orbit in `Conxian/conxius-orbit`):

- Every release PR/tag should reference the controlling parent issue/spec in `conxius-platform`.
- Release notes should state deployment safety assumptions and trust assumptions for operator-managed surfaces.
- Release scope must remain bounded to deployment/operator concerns (no broad protocol-ownership expansion).

## Lifecycle/control gate requirements

Before promoting a release candidate:

1. Run `pnpm run check:lifecycle-control` on the candidate branch/commit.
2. Ensure the latest `Lifecycle Control Gates` CI workflow run is passing (or record why CI is unavailable and attach local evidence).
3. Attach lifecycle/control evidence links per [`docs/runbooks/LIFECYCLE_CONTROL_VERIFICATION_EVIDENCE.md`](./docs/runbooks/LIFECYCLE_CONTROL_VERIFICATION_EVIDENCE.md).
4. Confirm rollback owner/escalation route and monitoring expectations per [`docs/runbooks/LIFECYCLE_CONTROL_GATE_OPERATIONS.md`](./docs/runbooks/LIFECYCLE_CONTROL_GATE_OPERATIONS.md).

## Confidence gates beyond minimum

Heavy suites (extended E2E, soak, manual exploratory QA, security deep-dive) are treated as **optional/nightly/manual confidence gates by default**.

Teams may promote any of these gates to required status checks when their release policy needs stricter controls.

## Creating a release manually (fallback)

If needed, create the GitHub Release manually from an existing tag:

```bash
gh release create vX.Y.Z --title "vX.Y.Z"
```

Prefer copying release notes from the matching `CHANGELOG.md` section.

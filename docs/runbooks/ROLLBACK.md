# Release Rollback Runbook

Use this runbook when a published tag is found to be unsafe, a post-release
verification fails, or a critical regression is confirmed against the latest
release.

## Triggers

- `release.yml` post-release verification fails.
- A critical regression is confirmed in production or by a downstream consumer.
- A security advisory requires withdrawing the release.

## Steps

1. **Freeze promotions.** Pause `auto-promotion.yml` for `staged → main`
   (`workflow_dispatch` only) until the rollback is complete.
2. **Identify the last good tag.** Use the previous `vX.Y.Z` tag whose
   `release-manifest.json` and post-release verification passed.
3. **Open a rollback PR.** Revert the offending merge commit on `main` through a
   reviewed PR; do not force-push `main`. Include the incident link and the
   replacement plan in the PR body.
4. **Cut a patch release.** Bump the patch version, complete
   `release/checklist.json`, merge through `staged`, and tag `vX.Y.(Z+1)`.
5. **Verify.** Confirm the new tag's `release.yml` run, Sigstore bundle, SBOM,
   and `release-manifest.json` are present, and run the post-release smoke checks.
6. **Record evidence.** Link the incident, rollback PR, replacement tag, and
   verification run in the release notes and the incident record.

## Ownership

- Incident owner: the release owner named in `release/checklist.json`.
- Approval: two maintainers for the rollback PR; one maintainer may approve an
  emergency rollback if the incident owner is unavailable.

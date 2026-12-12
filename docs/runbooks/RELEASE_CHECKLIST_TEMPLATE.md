# Release Checklist Template

The machine-readable checklist is `release/checklist.json` (schema
`conxian.release-checklist.v1`). Start from `release/checklist.example.json`;
the Release Preparation workflow creates the live file.

## Lifecycle/control gates (required)

- [ ] `pnpm run check:lifecycle-control` passes on the release candidate commit.
- [ ] The latest `lifecycle-control-gates` workflow run is passing (or local fallback evidence is attached).
- [ ] Rollback owner/escalation route is confirmed per `docs/runbooks/LIFECYCLE_CONTROL_GATE_OPERATIONS.md`.

## Human checklist

- [ ] Version bump matches conventional commits (`python3 scripts/release_notes.py --bump`).
- [ ] `CHANGELOG.md` and `release-notes.md` generated and reviewed.
- [ ] `release/checklist.json` completed; every required field is true or has a reason.
- [ ] Breaking changes have `breaking_changes: true` and a migration guide.
- [ ] Tests, secret scan, dependency review, and CodeQL pass.
- [ ] Attestations verify against `attestations/trust/keys.json`.
- [ ] Promotion evidence records source/target SHA, residue PASS, green checks, and dwell.
- [ ] Rollback plan and post-release verification are recorded.
- [ ] `staged -> main` promotion passes the release checklist gate.
- [ ] Annotated tag `vX.Y.Z` pushed; `release.yml` and post-release verification pass.

## Validate

```bash
python3 scripts/verify_release_checklist.py \
  --repo-root . --checklist release/checklist.json --version X.Y.Z
```

See `release/README.md` for the flow and `docs/runbooks/ROLLBACK.md` for rollback.

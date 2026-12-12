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

## Strict mode (default)

`scripts/verify_release_checklist.py` runs strict by default. It rejects:

- placeholder owners (`@owner`, `TODO`) and `release_pr <= 0`;
- zero or missing promotion SHAs, and verifies the recorded target is an
  ancestor of the recorded source;
- a release date in the future or a version not greater than the last tag;
- `docs_updated` / `runbooks_updated` false without a structured waiver
  (`owner`, `reason`, `expires`);
- `client_journey_matrix` / `test_infra_audit` not `pass` without a structured
  quality waiver;
- `codeql` or `commit_signature_audit` not `pass`;
- empty Sigstore bundles without a structured, unexpired waiver;
- a risk-aware soak below the required minimum: 12h standard, 24h for
  security/release-control or breaking changes, 48h for contracts/trust roots,
  measured on the exact staged-entry merge commit;
- attestations that fail signature verification against
  `attestations/trust/keys.json`.

Use `--lenient` only for local experiments. CI always runs `--strict`.

## Required checks and hangs

`Required Checks` (`All required checks complete`) waits for every check run on
the PR head, fails on any failure, and fails after 40 minutes if checks are still
pending. Add it to the branch rulesets so a PR cannot merge while tests are
running or hung. The release and CI jobs also carry explicit `timeout-minutes`.

### Ruleset requirement (admin, one-time)

The automation token cannot update repository rulesets. A repository admin must
add `All required checks complete` to the required status checks of the `dev`
(28371598), `main` (18509165), and `release-branches` (28386645) rulesets. After
that, a PR cannot merge while any check is pending or hung.

## Industry practice

The cycle follows the patterns used by release-please/semantic-release
(conventional commits, generated changelog, release PR), SLSA/Sigstore
(provenance, keyless signing, verification), Kubernetes/Rust release
checklists (release team, soak, signed artifacts), and DORA change control
(small batches, automated gates, rollback, post-release verification).

## Breaking changes

`scripts/release_notes.py --bump` detects `!` and `BREAKING CHANGE:` commits.
When breaking changes exist, the checklist must set `breaking_changes: true`,
provide a `migration_guide`, and use at least a minor bump before `1.0` (a major
bump after `1.0`).

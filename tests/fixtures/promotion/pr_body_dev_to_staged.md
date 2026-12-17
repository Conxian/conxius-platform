## Dev -> staged promotion

Immutable candidate generated from the exact `dev` revision recorded below.

### Exact promotion evidence

- Promotion source SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Promotion target-base SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Promotion commit window: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`

### Included changes

```text
abc123 feat: one
def456 fix: two
```


<!-- PROMOTION:DEV->STAGED -->
### Dev -> staged promotion checklist

- [x] Automated CI ran on the exact candidate; authoritative run: https://example/run/1
- [x] Required CI checks are enforced green before this PR merges (auto-promotion waits for them).
- [x] Wallet / signer / treasury boundary checks recorded (machine residue scan: RESIDUE_CLEAN).
- [x] Deployment boundary checks recorded (automated policy gate).
- [x] Submodule pins, lockfiles, and artifact provenance verified by CI (dependency-review, SBOM, audit).

> **Merge method:** merge with a **merge commit** (NOT squash or rebase). Squash-merging creates a divergent `staged` history and makes the next promotion conflict.

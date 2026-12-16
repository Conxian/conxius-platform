## Staged -> main promotion

Immutable candidate generated from the exact `staged` revision recorded below.

### Exact promotion evidence

- Promotion source SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Promotion target-base SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Promotion commit window: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`

### Included changes

```text
abc123 feat: one
def456 fix: two
```


<!-- PROMOTION:STAGED->MAIN -->
### Mainnet acceptance evidence pack

#### Promotion metadata
Source `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` -> target `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`; window `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`. Generated and validated by `.github/workflows/auto-promotion.yml`: the promotion automation is the accountable process and merges only after every required check (including this policy gate) is green.

#### Mainnet-only production scope
Production paths changed by this candidate: scripts/a.py, docs/b.md. All changes are mainnet-scoped; the machine residue scan below found no blocking contamination or testnet-only production paths.

#### Contamination and residue proof
RESIDUE_CLEAN

Computed by `scripts/residue_scan.py` over the `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` diff:

```text
no residue
```

#### Successful production validation
CI run: https://example/run/1
Required checks: green

The candidate is merged only after GitHub reports every required check green; a red check blocks the merge.

> **Merge method:** merge with a **merge commit** (NOT squash or rebase) to preserve `staged` lineage and avoid `main`/`staged` divergence.

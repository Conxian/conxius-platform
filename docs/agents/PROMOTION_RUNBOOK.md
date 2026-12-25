# Promotion runbook

Operating instructions for anyone — human or agent — promoting a change through
`dev` → `staged` → `main`. Policy lives in `scripts/branch_promotion_policy.py` and
`openspec/specs/mainnet-acceptance-evidence-pack/spec.md`; this page is how to work
with them without breaking them.

## The one rule that is not negotiable

**`mergeStateStatus: BLOCKED` on a pull request targeting `main` is a hard stop.**

Stop, and escalate to the repository owner. Do not merge through an admin bypass token.
Do not retry hoping the state clears. Do not treat the block as a transient condition.

`BLOCKED` on `main` means a required control is unsatisfied — most often a missing
approving review. An `OrganizationAdmin` bypass actor exists as break-glass access for
the owner. An agent using it converts a required control into an
advisory one, which is exactly the failure recorded in Conxian/conxius-platform#1687.

If a promotion genuinely must land without review, that is an owner decision recorded on
the pull request. It is not an agent decision.

## Required checks and the bypass actor

The declared contract (`platform/branch-protection/rulesets.json`) says a ruleset that
carries `required_status_checks` must not carry a bypass actor, and that the review rule
may remain owner-bypassable. **The live repository does not currently satisfy that
contract.** `scripts/verify_branch_protection.py` exits 1 on it; tracked in
Conxian/conxius-platform#1940.

Live state, read from `GET /repos/Conxian/conxius-platform/rulesets/{id}` on 2026-12-25:

| Ruleset | id | Refs | Rules | Required contexts | Bypass |
| --- | --- | --- | --- | --- | --- |
| `dev` | 28371598 | `dev` | `required_status_checks`, `deletion`, `non_fast_forward`, `pull_request` | five (below) | `OrganizationAdmin`, `pull_request` |
| `main` | 18509165 | `main`, `staged` | `pull_request` | none | none |
| `main-required-checks` | 29664366 | `main`, `staged` | `required_status_checks`, `deletion`, `non_fast_forward` | five (below) | `OrganizationAdmin`, `pull_request` |
| `main-required-extras` | 29454453 | `main` | `required_status_checks` | five (below) | `OrganizationAdmin`, `pull_request` |
| `release-branches` | 28386645 | `release/**` | `required_status_checks`, `deletion`, `non_fast_forward` | five (below) | `OrganizationAdmin`, `pull_request` |

The five enforced contexts: `ci/circleci: verify`, `ci/circleci: tests`,
`ci/circleci: gates`, `GitGuardian Security Checks`, `Socket Security: Pull Request Alerts`.

Two corrections to what this section previously said:

- The bypass is `OrganizationAdmin` only. It was narrowed on 2026-12-25 from a
  `RepositoryRole` 5 (repository admin) grant, which every admin token shared — including
  automation. It still sits on the rulesets that carry the required checks, so the
  contract is still violated; what changed is which class of actor can use it.
- The bypass sits only on the rulesets that carry the required checks; `main` and every
  review-only ruleset carry no bypass at all, so the pull request requirement and the
  force-push ban are hard on every lane.
  A ruleset bypass applies to the whole ruleset; it is not scoped to the review rule.
  Until #1940 is resolved, treat every required check here as advisory and gate on it
  yourself.

Do not add a bypass actor to a ruleset that carries required status checks, and do not
edit `rulesets.json` to match a violated live state — that turns a real failure into a
passing test. Run the verifier by hand while the Actions lane is billing-locked:

```bash
GH_TOKEN=<token with ruleset read> python3 scripts/verify_branch_protection.py
```

Both sets of rulesets cover `refs/heads/main` and `refs/heads/staged`, so the checks apply
to both lanes. Because the bypass currently sits on the rulesets that *do* carry the
required checks, a token with repository admin can merge a pull request into `main` or
`staged` while a required check is red or unfinished. That is the state #1940 exists to
close; it is not a licence to use the bypass.

The 2026-12-16 split was meant to fix exactly that. PR #1880 merged to `main` at
`04:05:54Z` with `Enforce branch promotion rules` already failing and
`All required checks complete` still running, because both rule kinds lived in one
bypassable ruleset and the automation merged with `gh pr merge --admin`.

The contract is declared in `platform/branch-protection/rulesets.json` and enforced by
`scripts/verify_branch_protection.py` (workflow `Branch Protection Contract`). Do not
recombine the two rule kinds. If you need break-glass, remove the check temporarily on
the pull request record and say so; do not add a bypass actor to a ruleset that carries
required status checks.

### The token that reads rulesets

`GET /repos/{owner}/{repo}/rulesets` needs repository **Administration: read**. The
workflow `GITHUB_TOKEN` cannot hold that permission, so the gate runs with
`secrets.ORG_RECONCILE_PAT` (organization secret, visibility `all`, so it resolves here).

A token that can merge does not automatically have this permission. A fine-grained PAT
scoped to `contents` and `pull_requests` returns HTTP 403 on a ruleset read. If that
happens the gate fails with the permission it needs rather than reporting compliance; the
fix is to add `Administration: read` to that token, not to weaken the gate.

`--rulesets-json <file>` checks a captured ruleset dump offline, which is how the tests
run and how you can review a proposed change without a token.

## The generated evidence pack

`.github/workflows/auto-promotion.yml` renders the pack with
`scripts/promotion_pr_body.py`. That renderer and `scripts/branch_promotion_policy.py`
are bound by `scripts/tests/test_promotion_pr_body_gate.py`: the generated body is fed to
the real gate, so a change to either side that breaks the other fails CI. This binding is
what was missing when #1880 failed — the gate gained a required line and the generator
never emitted it.

The automation records the approver field as `MISSING` at generation time and replaces it
with the real logins once a code owner approves.

## Before you open a promotion

1. Confirm the candidate is an exact source revision. `promotion/staged-to-main-<sha>`
   must point at the `staged` head. Never use "Update branch" on a promotion PR — it
   merges the base into the immutable candidate and the gate rejects it.
2. Confirm required checks are green **on that exact commit**, not on the branch a day
   earlier.
3. Run the residue scan over the promotion window and record the result.
4. Write the evidence pack into the pull request body.

## Writing the evidence pack

The pack goes under `### Mainnet acceptance evidence pack`. The gate reads tokens, so
these lines must exist and be exact:

| Line | Required value |
| --- | --- |
| CI run URL | `https://github.com/<org>/<repo>/actions/runs/<id>` for the promotion commit |
| `Required checks: green` | literal |
| `Residue scan result: PASS` | literal |
| `Required approvers (CODEOWNERS):` | the approvers, or `MISSING — <reason>` |
| `Promotion source SHA` | the 40-character candidate SHA (generated candidates only) |

Placeholders such as "Complete all fields" or "Complete before review" fail the gate. So
does omitting the approver line.

### Recording an absent approver

When no code owner has approved the candidate, record it:

```
- Required approvers (CODEOWNERS): MISSING — no code-owner review; merged by operator decision under #1687
```

The gate accepts this and prints a `NOTICE` naming the field. That is a declared gap, not
a complete pack. Never describe such a promotion as reviewed.

## Dry-running the gate locally

The gate reads a pull request event, so you can test a pack before pushing it:

```bash
python3 - <<'PY'
import json
body = open("/tmp/pack.md").read()
json.dump({"repository": {"full_name": "Conxian/<repo>"},
           "pull_request": {"number": 1, "body": body,
                            "base": {"ref": "main", "sha": "<main-sha>", "repo": {"full_name": "Conxian/<repo>"}},
                            "head": {"ref": "promotion/staged-to-main-<sha>", "sha": "<sha>", "repo": {"full_name": "Conxian/<repo>"}},
                            "user": {"login": "operator"}}}, open("/tmp/event.json", "w"))
PY
python3 scripts/branch_promotion_policy.py --event-path /tmp/event.json
```

Exit 0 means accepted. Exit 1 prints every reason.

## Lane hygiene

- Promotion PRs are generated automatically on each push to the lower branch. Merging one
  generates the next; that is normal, not a loop to chase.
- A `staged` branch that appears "ahead" of `main` with **zero changed files** is backmerge
  plumbing, not an unpromoted change. Compare trees before treating it as a backlog:

```bash
gh api repos/<org>/<repo>/compare/main...staged --jq '.files|length'
```

## Dwell window

`MIN_MAINNET_DWELL_HOURS` controls how long a candidate must sit in `staged`. The workflow
falls back to `12` when the repository or organization variable is unset. Read the
Auto-Promotion run log for the printed `MIN_MAINNET_DWELL_HOURS:` value — that is the value
actually in force, and it may be overridden by a variable the workflow cannot see.

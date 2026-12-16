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
approving review. The `OrganizationAdmin` bypass actor exists as break-glass access for
the owner. An agent using it converts a required control into an advisory one, which is
exactly the failure recorded in Conxian/conxius-platform#1687.

If a promotion genuinely must land without review, that is an owner decision recorded on
the pull request. It is not an agent decision.

## Required checks cannot be bypassed

The owner bypass covers the **review** rule and nothing else. On 2026-12-16 the
`main` ruleset was split so that this is structurally true, not just intended:

| Ruleset | Rules | Bypass |
| --- | --- | --- |
| `main-required-checks` | `required_status_checks` (9 contexts), `deletion`, `non_fast_forward` | none |
| `main` | `pull_request` (1 approval, code-owner review) | `OrganizationAdmin` |
| `main-required-extras` | `required_status_checks` (`Validate action version tags`) | none |

Both rulesets cover `refs/heads/main` and `refs/heads/staged`, so the checks apply to
both lanes. Because the bypass sits on a ruleset that carries no required checks, no
token — owner, admin, or automation — can merge a pull request into `main` or `staged`
while a required check is red or unfinished.

This was not true before that date. PR #1880 merged to `main` at `04:05:54Z` with
`Enforce branch promotion rules` already failing and `All required checks complete` still
running, because both rule kinds lived in one bypassable ruleset and the automation
merged with `gh pr merge --admin`.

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

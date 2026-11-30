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

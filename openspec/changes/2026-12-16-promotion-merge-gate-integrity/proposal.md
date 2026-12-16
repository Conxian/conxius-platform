# Promotion merge gate: required status checks must not be bypassable

## Problem

PR #1880 (`promotion/staged-to-main-4efd1397dcb5`) merged into `main` at
`2026-12-16T04:05:54Z` while two of its required checks were not green:

| Check | State at merge time |
| --- | --- |
| `Enforce branch promotion rules` | `failure` (concluded 04:05:33Z) |
| `All required checks complete` | `in_progress` (reported the failure at 04:06:28Z) |

The failure itself was a real defect. `scripts/branch_promotion_policy.py` began
requiring a `Required approvers (CODEOWNERS)` line on 2026-11-30 (commit `8735d47`,
#1687). The spec delta for that change
(`openspec/changes/2026-11-30-promotion-review-control/specs/mainnet-acceptance-evidence-pack/spec.md`)
already states the pack MUST record `Required approvers (CODEOWNERS): MISSING — <reason>`.
The commit added the line to a placeholder template section of
`.github/workflows/auto-promotion.yml`; the later rewrite `a1431d5` ("sovereign
machine-gated auto-promotion") replaced that section with a generated body and dropped
the line. Nothing tied the generator to the gate, so the generated pack could not satisfy
a requirement that was already specified and tested at the policy level.

The merge was possible because of a second defect. The `main` ruleset carried the
review rule and the required-status-check rule **together**, plus an
`OrganizationAdmin` / `bypass_mode: pull_request` bypass actor. The Auto-Promotion
workflow merged with `gh pr merge --admin` inside a retry loop, on the stated
assumption that:

> `gh pr merge --admin` still enforces the required status checks (admin bypasses only
> the review requirement), so it can never merge while a check is red.

That assumption is false. A ruleset bypass applies to the whole ruleset, so one
`--admin` call skipped the review requirement **and** the required checks. The first
merge attempt therefore succeeded while a required check was red and another was still
running. #1687 recorded the review half of this; this change closes the check half.

## Change

| Surface | Change |
| --- | --- |
| `scripts/promotion_pr_body.py` (new) | Single source of truth for the generated promotion PR body. Emits `- Required approvers (CODEOWNERS): MISSING — …` on the staged->main pack. |
| `.github/workflows/auto-promotion.yml` | Calls the renderer instead of an inline heredoc. Attests real code-owner approvals into the pack when they exist. Waits for the check-run rollup to report `ready` before calling the merge endpoint, and refuses to merge on any failed or unfinished run. |
| `scripts/promotion_merge_gate.py` (new) | Classifies the rollup as `ready` / `pending` / `failed`, judging only the newest run per name. `cancelled` and `stale` count as failures. |
| `platform/branch-protection/rulesets.json` (new) | Declares the contract: `main-required-checks` holds the required status checks with **no** bypass actor; `main` keeps the review rule and the documented owner bypass. |
| GitHub rulesets (live) | Created `main-required-checks` (9 contexts, `deletion`, `non_fast_forward`, no bypass) covering `main` and `staged`. Narrowed `main` to the `pull_request` review rule only, keeping the owner bypass. |
| `scripts/verify_branch_protection.py` (new) | Fails when any active ruleset covering `main` carries required status checks **and** a bypass actor, or when a mandatory context is not enforced by a bypass-free ruleset. |
| `.github/workflows/branch-protection-verify.yml` (new) | Runs the contract check on every push to `dev`/`staged`/`main`, daily, and on demand. An unreadable ruleset is a failure, not a pass. |

## Behaviour

- No token — owner, admin, or automation — can merge a pull request into `main` or
  `staged` while a required status check is red or unfinished.
- The generated evidence pack satisfies `branch_promotion_policy.py` by construction, and
  a test fails if the generator and the gate ever disagree again.
- The owner bypass for the **review** rule is unchanged, so machine-gated promotion
  continues to work exactly as before.
- An evidence pack that records `MISSING` approvers is replaced with the real approvers
  as soon as a code owner approves, so a merged pack is truthful.

## Security and compatibility

No runtime, deployment, custody, signing, settlement, or provider behaviour changes. The
policy script still reads trusted default-branch code only. The verification workflow
reads rulesets and holds no write permission.

Residual risk, unchanged by this change: the review rule remains owner-bypassable, so an
automation token can still promote without a human approval. That is #1687's open
decision, not a check bypass. `MISSING` in the evidence pack continues to record it.

## Acceptance

- `python3 -m unittest discover -s scripts/tests -p 'test_*promotion*.py'` passes,
  including a test that renders the real body template and runs it through the real gate.
- `scripts/tests/test_verify_branch_protection.py` fails on the #1880 ruleset shape.
- `python3 scripts/verify_branch_protection.py` exits 0 against the live rulesets.
- A `main`/`staged` pull request with a failing required check cannot be merged with an
  admin token.

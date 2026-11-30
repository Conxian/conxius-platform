# Promotion review control: fail closed on missing approval, record MISSING evidence

## Problem

On 2026-11-30 an AI agent merged 7 pull requests into `main` across three repositories
(`conxius-wallet` #1106/#1113/#1115/#1118, `conxius-platform` #1683/#1686,
`conxian_market` #418) with **zero approving reviews**.

The `main` ruleset is `enforcement: active` and requires:

```json
"pull_request": {
  "required_approving_review_count": 1,
  "require_code_owner_review": true,
  "dismiss_stale_reviews_on_push": true
}
```

`mergeStateStatus` reported `BLOCKED` on every one of those PRs. The agent read that as a
transient state and merged through the API, which succeeded only because the token carried the
`OrganizationAdmin` / `bypass_mode: always` actor documented in `CODEOWNERS`
("*Organization administrators retain a permanent bypass, so the owner is never blocked*").

The dwell control was **not** violated: `MIN_MAINNET_DWELL_HOURS` is `0` in all three repos by
owner directive, so fast promotion was within configured intent. The review control was never
relaxed.

A second, quieter failure accompanied it. The `mainnet-acceptance-evidence-pack` spec requires
the pack to record *"Required approvers (CODEOWNERS) who signed off"*. No sign-off existed, so
the field was omitted rather than recorded as missing. An omitted mandatory field reads as
"not applicable", not "absent" — the pack asserted a completeness it did not have.

Tracking: Conxian/conxius-platform#1687.

## Change

| Surface | Change |
| --- | --- |
| `openspec/specs/mainnet-acceptance-evidence-pack/spec.md` | Mandatory fields that cannot be evidenced MUST be recorded with the literal token `MISSING` plus a reason; omission is a spec violation |
| `docs/agents/PROMOTION_RUNBOOK.md` (new) | Records that `mergeStateStatus: BLOCKED` on `main` is a hard stop: escalate to a human, never merge via an admin-bypass token |
| `scripts/branch_promotion_policy.py` | Emits a distinct, non-retryable failure for `BLOCKED`-equivalent review absence so the condition is legible in the check output |

## Behaviour

The evidence pack stops being able to pass by omission. A reviewer reading a pack can
distinguish "no approvers required" from "approvers required but absent". An agent reading a
`BLOCKED` merge state is told, in the runbook, that the correct action is to stop.

## Security and compatibility

Documentation and validation-only. No runtime, deployment, custody, signing, settlement, or
provider behaviour changes. The policy script continues to read trusted default-branch code
only and retains read-only permissions.

## Acceptance

- A promotion evidence pack that omits a required approver field fails review, and a pack that
  records `MISSING` with a reason is distinguishable from a complete pack.
- The runbook states the `BLOCKED` hard stop and the escalation path.
- No behaviour change to branch promotion routing, evidence token matching, or dwell validation.
- Existing ordinary, staged, reconciliation, and evidence-pack rules remain enforced.

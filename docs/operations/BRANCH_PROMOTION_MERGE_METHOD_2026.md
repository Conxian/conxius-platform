# Branch Promotion Merge Method

**Status:** Active · **Owner:** Platform · **Applies to:** every `promotion/*` pull request

## The rule

Merge a `promotion/*` pull request with **Create a merge commit**. Never squash it, never rebase it.

`staged` must be entered by a two-parent merge commit. `scripts/validate_staged_dwell.sh` reads
the parent count of the exact `staged` head and refuses to supply dwell evidence for anything
else:

```text
error=staged head must be an exact two-parent merge commit; staged-entry evidence is unavailable
```

A rebase or squash merge rewrites the candidate into a single-parent commit. The tree is
identical, every test still passes, and nothing looks wrong — but the staged-entry evidence the
`staged -> main` lane depends on no longer exists. The Auto-Promotion job then fails closed on
every push to `staged` and on every hourly re-check, so no `staged -> main` candidate can be
generated until the topology is restored.

This repository allows merge, rebase, and (historically) squash merges at the API level. The
merge method is a reviewer choice, so the lane cannot rely on the setting. It relies on this
document and on the topology check below.

## Why the lane needs a merge commit

The dwell gate answers one question: *when did this exact `staged` revision enter `staged`?*
A merge commit answers it from git alone — its committer timestamp is the entry event and its
second parent is the promoted candidate. A rebased commit answers nothing: its timestamp is
whenever the rebase ran, and its ancestry says the change was committed straight onto `staged`.

## Detection

`.github/workflows/staged-entry-topology.yml` runs
`scripts/validate_staged_dwell.sh` on every push to `staged`. A single-parent head fails
immediately, on the merge commit itself, instead of surfacing later from the hourly promotion
job.

## Recovery

A single-parent `staged` head blocks the lane. Restore the topology by promoting a real change
through the lane with a merge commit:

1. Land a change on `dev` through a pull request merged with **Create a merge commit**.
2. Dispatch Auto-Promotion (`source_branch=dev`, `target_branch=staged`) or wait for the push
   trigger. It creates `promotion/dev-to-staged-<dev-sha>` and a draft pull request.
3. Merge that pull request with **Create a merge commit**.

`staged` now has a two-parent head and the dwell clock restarts from that merge.

Do not "repair" the topology by pushing a hand-made merge commit to `staged`, and do not relax
`scripts/validate_staged_dwell.sh` to accept a single parent. Both hide the condition the gate
exists to catch.

## History

- 2026-11-30: #1717 (`promotion/dev-to-staged-1673833`) was merged with a rebase. `staged` head
  became `b6851e0` with one parent and Auto-Promotion run
  [46383735147](https://github.com/Conxian/conxius-platform/actions/runs/46383735147) failed
  closed. Recorded here because nothing in the repository documented the requirement.

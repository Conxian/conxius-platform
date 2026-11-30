# Organization-Wide Alignment Audit — 2026-11-29

**Scope:** All 14 visible repositories in the `Conxian` organization.
**Mode:** Read-only. No remote repository, branch, workflow, or setting was modified.
**Canonical pin source:** `Conxian/conxian-business` → `.github/LTS_VERSIONS.json`
(last updated 2026-11-22).

**Interpretation rule:** A local check passing is evidence about this repository
only. Organization readiness cannot be claimed from this repository, and the
items in [Owner-coordinated actions](#6-owner-coordinated-actions) require
repository owners with permissions this audit did not hold.

---

## 1. Repository matrix

| Repository | Default branch | Node pin | Rust pin | Workflows | Open issues | Open PRs | `main` ruleset |
|---|---|---|---|---|---|---|---|
| conxian-gateway | main | `>=26 <27` | 1.100.0 | 19 | 25 | 1 | active, 4 rules |
| lib-conxian-core | main | — | 1.100.0 | 15 | 2 | 1 | active, 4 rules |
| .github-private | main | — | — | 3 | 6 | 0 | active, **no required checks** |
| conxian-business | main | `>=26 <27` | **none pinned** | 40 | 80 | 0 | active, 4 rules |
| conxian-nexus | main | — | 1.100.0 | 10 | 5 | 2 | active, 4 rules |
| conxian-tenant0-access | main | — | — | 3 | 0 | 0 | **no rulesets** |
| conxian_market | main | `>=26 <27` | — | 8 | 9 | 1 | active, 4 rules |
| conxius-enclave-sdk | main | — | 1.100.0 | 19 | 9 | 1 | active, **no PR rule** |
| conxius-wallet | main | `>=26 <27` | — | 8 | 4 | 1 | active, 4 rules |
| conxian-labs-site | main | `>=26 <27` | — | 5 | 2 | 0 | active, 4 rules |
| conxius-platform | main | `>=26 <27` | — | 24 | 7 | 1 | active, 4 rules |
| conxian-org-site | main | `>=26 <27` | — | 3 | 2 | 0 | active, 4 rules |
| .github | main | — | — | 5 | 6 | 0 | active, 4 rules |
| conxian.github.io *(archived)* | main | — | — | 1 | 0 | 0 | active, **no required checks** |

Documentation presence:

| Repository | `AGENTS.md` | `docs/GAPS.md` | `.github/LTS_VERSIONS.json` |
|---|---|---|---|
| conxian-gateway | yes (65 lines) | no | no |
| lib-conxian-core | yes (161) | no | no |
| .github-private | yes | no | no |
| conxian-business | yes | yes | **yes** |
| conxian-nexus | yes (246) | no | no |
| conxian-tenant0-access | **no** | no | no |
| conxian_market | yes (74) | no | no |
| conxius-enclave-sdk | yes (84) | no | no |
| conxius-wallet | yes (246) | no | no |
| conxian-labs-site | yes (124) | no | no |
| conxius-platform | yes (337) | yes | no |
| conxian-org-site | yes (22) | no | no |
| .github | yes (55) | no | no |
| conxian.github.io *(archived)* | no | no | no |

---

## 2. Findings — version pins

1. **Node is fully aligned.** All seven repositories with a `package.json` pin
   `"node": ">=26 <27"`, matching canonical `26`. No drift.
2. **`conxian_market` and `conxian-labs-site` have no `packageManager` field.**
   The other five Node repositories declare `pnpm@12.21.0`. Those two float to
   whatever pnpm the runner ships.
3. **`conxian-business` — the repository that owns the canonical pin file — pins
   no Rust version.** Its workspace `Cargo.toml` declares neither `rust-version`
   nor `edition`, and there is no `rust-toolchain.toml`. It inherits nothing
   from its members' 1.100.0 pins.
4. **Rust edition drift is organization-wide.** `conxian-gateway`,
   `lib-conxian-core`, `conxian-nexus`, and `conxius-enclave-sdk` all declare
   `edition = "2021"`, while canonical `rust_edition` is `2024` for both `lts`
   and `stable`. The canonical file already records this as unresolved.
5. **Rust toolchain pinning is consistent where present.** All four repositories
   with `rust-toolchain.toml` pin `channel = "1.100.0"` and set
   `rust-version = "1.100.0"`. Minor: `conxian-nexus` uses `profile = "default"`
   while the other three use `profile = "minimal"`.
6. **The canonical pin file exists in one repository of fourteen.**
   `.github/LTS_VERSIONS.json` is only in `conxian-business`, so thirteen
   repositories cannot drift-check locally.
7. **`docs/GAPS.md` exists in two of fourteen** (`conxian-business`,
   `conxius-platform`).

---

## 3. Findings — reusable CI (largest drift)

8. **No repository consumes reusable workflows from `Conxian/conxian-business`.**
   All 163 workflow files across the organization were fetched and grepped for
   `uses: Conxian/conxian-business`. Zero matches. `conxian-business` hosts 40
   workflows — the largest CI surface in the organization — and nothing
   references them.
9. **There is exactly one cross-repository reusable-workflow call in the
   organization:** `conxian-gateway/.github/workflows/dependency-review.yml` →
   `Conxian/.github/.github/workflows/dependency-review.yml@e5c58c9`, pinned by
   SHA. Every other repository re-implements its own copy.
10. **CI duplication is measurable.** `branch-promotion-policy.yml` appears in 10
    repositories, `auto-promotion.yml` in 9, `promotion-policy-tests.yml` in 8,
    `secret-scan.yml` in 7, `neon_workflow.yml` in 5, `cargo-audit.yml` in 3.
    These are copies, not reusable calls.

---

## 4. Findings — governance

11. **`conxian-tenant0-access` has no rulesets and no branch protection.** It is
    the only live repository in the organization with no governance on `main`.
12. **`conxius-enclave-sdk`'s active `main` ruleset (id 28337542) is missing the
    `pull_request` rule.** It carries `deletion`, `non_fast_forward`, and
    `required_status_checks` only, so merges are not strictly gated on a pull
    request.
13. **Two active rulesets have no required status checks:**
    `.github-private` (id 27090552) and `conxian.github.io` (id 23017160).
    `.github-private` is live and is the organization governance repository.
14. **Eleven repositories carry a disabled ruleset named "Code Quality Copilot
    review for default branch"** with `enforcement: disabled`. It is provisioned
    but never switched on. Four repositories lack it entirely.
15. **Ruleset ref scope is inconsistent.** Six repositories scope `main` to
    `["~DEFAULT_BRANCH", "refs/heads/staged", "refs/heads/dev"]`; five scope only
    `["~DEFAULT_BRANCH"]`; `conxius-platform` uses explicit
    `["refs/heads/main", "refs/heads/staged", "refs/heads/dev"]`; and
    `conxian-org-site` uses only `["refs/heads/main"]`. The hardcoded `main`
    references mean a default-branch rename would silently ungovern two
    repositories.
16. **Additional branch rulesets exist in three repositories only:**
    `conxian-nexus` has `dev`, `conxius-enclave-sdk` has `staged-dev`,
    `conxius-wallet` has `dev` and `main-codeql`.
17. **`AGENTS.md` is absent from `conxian-tenant0-access`.** It is the only live
    repository without one. Depth varies from 22 lines (`conxian-org-site`, which
    opens at `## Development` with no top-level heading) to 337 lines
    (`conxius-platform`).

---

## 5. Unavailable evidence

Recorded honestly. No value was guessed.

| Check | Result across all 14 repositories | Cause |
|---|---|---|
| `GET /repos/{repo}/branches/main/protection` | **HTTP 403** | `Resource not accessible by integration` |
| `GET /repos/{repo}/dependabot/alerts?state=open` | **HTTP 403** | Token lacks Dependabot-alerts permission |
| `GET /repos/{repo}/secret-scanning/alerts?state=open` | **HTTP 403** | Token lacks secret-scanning permission |

The token reports empty `X-OAuth-Scopes`, which explains all three refusals.
`GET /repos/{repo}/rulesets` returned HTTP 200 for all 14, so ruleset findings
are complete and trustworthy.

**Consequence:** Dependabot and secret-scanning status is **unknown, not clean**,
for every repository in the organization. Treating "no alerts returned" as "no
vulnerabilities" would be a false claim.

Method note: `search/code` was not used to answer the reusable-workflow question.
It returned two false positives in `lib-conxian-core` (an issue reference in a
comment and a `gh issue comment` command). The answer above comes from fetching
all 163 workflow files and grepping for `^\s*uses:\s*['"]?Conxian/`.

---

## 6. Owner-coordinated actions

None of these was applied. Each needs permissions or decisions this audit did not
hold.

| # | Action | Owner |
|---|---|---|
| 1 | Grant audit credentials (`security_events` + admin read), then re-run the three blocked checks. Until then Dependabot and secret-scanning state is unverified. | Org owner |
| 2 | Apply the standard `main` ruleset to `conxian-tenant0-access` and add an `AGENTS.md`. | `conxian-tenant0-access` owner |
| 3 | Add `required_status_checks` to `.github-private`; add the `pull_request` rule to `conxius-enclave-sdk`'s ruleset. | Respective owners |
| 4 | Decide the reusable-CI question: adopt `conxian-business` reusable workflows and delete the duplicated copies, or declare the hub non-reusable and stop maintaining it as one. The organization currently pays for 40 hub workflows that nothing consumes. | `conxian-business` owner |
| 5 | Add `rust-toolchain.toml` and `rust-version`/`edition` to `conxian-business` so the canonical repository obeys its own pin. | `conxian-business` owner |
| 6 | Schedule the `edition` 2021→2024 migration across the four Rust repositories. Canonical already prescribes it for LTS v1.0. | Rust repository owners |
| 7 | Add `packageManager: pnpm@12.21.0` to `conxian_market` and `conxian-labs-site`. | Respective owners |
| 8 | Distribute `.github/LTS_VERSIONS.json`, or add a CI job that fetches canonical and diffs locally, so drift is detected per repository. | Org owner |
| 9 | Enable or delete the 11 disabled "Code Quality Copilot review" rulesets. Provisioned-but-disabled governance reads as governance that does nothing. | Org owner |
| 10 | Normalize ruleset ref scope to `~DEFAULT_BRANCH` in `conxius-platform` and `conxian-org-site`. | Respective owners |
| 11 | Triage the `conxian-business` backlog: 80 open issues, 0 open PRs, on the organization's canonical repository. | `conxian-business` owner |
| 12 | Refresh `lib-conxian-core.toolchain_file` in the canonical pin file — it still reads `"none (gap: add rust-toolchain.toml)"` although that file now exists at 1.100.0. | `conxian-business` owner |

---

## 7. Corrected in this repository

The audit found drift inside `conxius-platform`'s own organization model. These
were corrected here because they are inside this repository's boundary:

| Drift | Correction |
|---|---|
| `Conxian/Conxian` listed as an active organization repository; resolves to HTTP 404 | Removed |
| `Conxian/conxian_ui` listed as an active organization repository; resolves to HTTP 404 | Removed |
| `Conxian/conxian.github.io` listed as `active`; GitHub reports `archived: true` | Marked `archived` and added to `platform/repository-references.json` |
| `Conxian/conxian-tenant0-access` missing from the catalog; exists and is active | Added |
| `Conxian/conxian-org-site` missing from the catalog; exists and is active | Added |
| `verify_repository_references.py` only checked `services[]`, so an archived repository could be listed as an active organization surface without failing CI | Extended to reconcile `organizationRepositories` and wired into the lifecycle gate |

---

## 8. What this audit does not claim

- Organization readiness is **not** established. Eleven of fourteen repositories
  have governance gaps, and security-alert state is unknown for all fourteen.
- The canonical pin file is the authority for versions, and it is itself stale in
  one field (`lib-conxian-core.toolchain_file`).
- No repository was modified. No PR was opened against an external repository.
- Findings describe the state observed on 2026-11-29. They are not a
  standing guarantee.

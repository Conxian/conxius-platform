# Contributing to Conxius Platform

Thanks for contributing to `conxius-platform`.

## Scope

This repository contains platform and environment tooling for the Conxian ecosystem. Keep contributions focused on infrastructure, orchestration, and developer tooling.

This repository is organized as a pnpm monorepo containing multiple platform services under `services/`.

For service-specific conventions, see:

- `services/admin-dashboard/CONTRIBUTING.md`
- `services/admin-pulse-bos/CONTRIBUTING.md`
- `services/elizaos-plugin-conxian/CONTRIBUTING.md`

## Issue routing

Use this repository's issues for platform/orchestration work only (CI/workflows, environment scaffolding, integration harnesses, and operator tooling). This is the **live issue-execution lane** as defined in [`GOVERNANCE.md`](./GOVERNANCE.md#2-live-issue-execution-lane-what-we-are-doing-right-now).

For portfolio strategy, legal/finance operations, or non-platform product planning, route work to the owning repository in `docs/REPOSITORY_TAXONOMY.md` or the Conxian Linear `CON` workspace.

Historical sweep reports, closed-phase review findings, and archived task summaries are preserved in the **historical context lane** (`docs/archived-reports/`, `docs/archived-tasks/`, `docs/archived-scripts/`). Do not create live issues to re-litigate closed historical findings unless a new governance baseline change is proposed via OpenSpec.

## Getting started

Prerequisites:

- Node.js `>=20.19.0`
- `pnpm` (via Corepack)
- Python `>=3.11` (for platform adapters and audit tooling)

```bash
corepack enable
pnpm install
pip install -r requirements-dev.txt
make init
```

Use development credentials only. Never commit real secrets, private keys (`*.key`, `*.pem`, `*.p12`, `*.pfx`, `*.keystore`), or certificates (`*.crt`, `*.cer`). Follow strict environment hygiene: do not commit `.env` or `.env*.local` files, `.DS_Store`, or generated test/build artifacts (`test-results/`, `playwright-report/`, `blob-report/`). Use provided templates like `.env.example`, `.env.schema`, or service-specific templates (e.g., `services/admin-dashboard/.env.admin.example`) for local configuration.

Follow [`docs/LOCAL_DEVELOPMENT.md`](./docs/LOCAL_DEVELOPMENT.md) for the
direct-versus-Compose ports, placeholder/stub boundaries, documentation
validation commands, and the exact limits of `make auth`.

## Change workflow

1. Create a branch from `dev` with a descriptive name.
2. Keep changes scoped and include documentation updates when behavior changes.
3. For significant architecture/process changes, add an OpenSpec proposal under `openspec/changes/`.

### Branch naming and promotion

Branches feed a three-stage promotion lane (`dev` -> `staged` -> `main`). Only
`dev` accepts ordinary work branches; `staged` and `main` accept promotion
candidates only.

Work branches must start with one of these prefixes:

```text
feat/  feature/  fix/  docs/  chore/  hotfix/  dependabot/  infra/
ops/   ci/       security/  proof/  agent/  openhands/  work/
```

`scripts/branch_promotion_policy.py` enforces this list and fails the
`Enforce branch promotion rules` check for any other prefix, including
tool-specific names such as `bountyops/`. Open pull requests against `dev`.

Pull requests into `dev` must also carry the feature checklist marker
`<!-- PROMOTION:FEATURE->DEV -->` (or a `### Feature -> dev promotion checklist`
heading) in the body. Do not open work branches directly against `main`.

## Validation

Run the checks relevant to your changes before opening a PR:

```bash
pnpm lint
pnpm typecheck
pnpm test
pnpm run test:python
python3 scripts/maintenance/system_audit.py
python3 scripts/maintenance/hardened_audit.py
python3 scripts/verify_documentation.py
```

You can run targeted checks for a specific package with
`pnpm --filter <package> run <script>`. For example, the Phase 7 dashboard
selection is `pnpm --filter admin-dashboard run test:phase7`.

## Security and policy

- Follow `SECURITY.md` for vulnerability reporting and credential exposure boundaries.
- Keep environment templates in `.env.example`, `.env.schema`, and `.env.production.schema`; do not commit secrets.
- **Environment Isolation**: Service-specific secrets (e.g., for the Admin Dashboard) must be kept in their respective service directories using the `.env.admin` or `.env.admin.local` pattern, which is globally ignored.
- **Key & Artifact Containment**: Ensure all private keys, certificates, secrets directories (`.m2m/`, `.secrets/`), and test/build artifacts (`node_modules/`, `dist/`, `build/`, `.next/`, `test-results/`, `playwright-report/`, `blob-report/`) remain uncommitted and compliant with root and service `.gitignore` policies.
- Respect repository ownership and review expectations in `CODEOWNERS`.

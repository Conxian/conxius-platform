# conxian/ci CircleCI orb

Every Conxian repository builds through this orb instead of carrying its own CircleCI
config. That is the whole point: on 2026-12-22 one broken job existed in six
repositories and had to be fixed five times, because six copies of the config had
drifted from each other.

## What lives here

- the pinned images (`cimg/node:26.13.1`, `cimg/rust:1.100.0`)
- dependency install and cache logic for npm and pnpm
- how each runner produces JUnit, and `store_test_results`
- the cargo cache and the system libraries Rust needs for TLS linkage

Repositories declare only what genuinely differs: package manager, runner, target.

## Jobs

| Job | Use |
| --- | --- |
| `lane-check` | Prove CircleCI is wired. Used where a repository has no build. |
| `node-verify` | Install, then run `build_cmd`. |
| `node-test` | Install, then run the suite and publish JUnit. |
| `rust-test` | `cargo test --locked` with the registry cached. |

## Changing it

1. Edit `conxian-ci.yml`.
2. Validate: `circleci orb validate conxian-ci.yml`.
3. Publish a **dev** version and prove it on one repository before releasing:
   `circleci orb publish conxian-ci.yml conxian/ci@dev:0.1.2-test1`
4. Publish the release: `circleci orb publish conxian-ci.yml conxian/ci@0.1.2`.
5. Update `platform/ci/circleci-orb.json`, then migrate the repositories.

`verify_ci_orb_pin.py` fails if the pin is a dev version, if the orb source is
incomplete, or (with `--live`) if any repository references a different version. That
gate is what stops the drift from coming back.

## What stays in the repositories

Jobs with no shared invariant: `conxian-tenant0-access`'s vault and credential checks,
`conxius-platform`'s lifecycle gates, and `conxian-business`'s machine-executor image
build.

## Authentication

Publishing needs a CircleCI token with orb write access:
`circleci orb publish conxian-ci.yml conxian/ci@<version> --token "$CIRCLE_TOKEN"`.

# Unified CLI Installer

## Problem

#1555 records that a client cannot self-host a Conxian stack: the compose defaults are
nginx placeholders, there is no `nexus` service, `@conxian/cli` is unpublished with no
`bin`, and G-67 is pre-flight only with no post-install recovery path. The installer
logic existed but only as `services/admin-dashboard/src/lib/support/installer.ts` —
reachable by nobody outside the dashboard.

## Change

- Add `packages/cli` (`@conxian/cli`) with `bin` entries `conxian` and
  `conxian-installer`. Commands: `init`, `validate`, `env`, `generate`, `preflight`,
  `doctor`.
- Deployment generators for docker-compose, NixOS, Helm, and systemd. Every renderer
  refuses an unpinned or `:latest` image and emits secret *references*, never literals.
- `doctor` classifies each failure into a remediation class (nexus-safety-mode,
  ephemeral-cache, dns-drift, auth, unreachable, misconfigured) and reports
  `automated: false` for all of them. `--watch` reports state transitions only.
- Add a real `nexus` service to `docker-compose.yml`.
- Add `scripts/verify_compose_images.py`, wired into the lifecycle gates, so every
  placeholder is named in CI output rather than passing silently.
- Make `packages/cli/src/installer.ts` canonical and generate the dashboard copy from
  it, with `check:installer-core-sync` failing on drift.

## Acceptance

- `conxian init` writes a mode-0600 config and redacts secrets on output.
- `conxian generate` exits 2 on an unpinned image and 0 on a pinned one.
- `conxian preflight` exits 1 when any component is unhealthy.
- `conxian doctor` produces one classified remediation per failing component.
- Generated compose contains a real `nexus` service and no secret literals.
- 25 CLI tests and 16 dashboard installer tests pass.

## Boundaries preserved

No custody, signing, treasury, or protocol execution. The CLI writes the client's own
configuration to the client's own disk; it never transmits a credential to Conxian.

## Deferred to owners

Publishing signed Gateway and Nexus OCI images is owner-side (#1555 item 1). The
compose `nexus` service and every placeholder are reported by the gate until those
images exist.

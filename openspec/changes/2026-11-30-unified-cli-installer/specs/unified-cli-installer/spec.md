# Unified CLI Installer

## ADDED Requirements

### Requirement: A single install command exists

The repository SHALL publish `@conxian/cli` with `bin` entries so a client can invoke
the installer as `conxian` or `conxian-installer`.

#### Scenario: invoking the published binary
- **WHEN** a client runs `conxian --version`
- **THEN** the command prints the version and exits 0

### Requirement: Exit codes distinguish failure kinds

Exit code 0 SHALL mean success, 1 SHALL mean a check failed, and 2 SHALL mean a usage
or input error.

#### Scenario: unpinned image
- **WHEN** `conxian generate` is invoked without a pinned image tag
- **THEN** it exits 2 and names the flag that needs a value

#### Scenario: failing diagnostics
- **WHEN** `conxian preflight` finds an unhealthy component
- **THEN** it exits 1

### Requirement: Generated artifacts never inline secrets

Rendered deployment artifacts SHALL reference secrets through environment variables or
an existing Kubernetes Secret, and SHALL NOT contain a secret value.

#### Scenario: compose rendering
- **WHEN** a compose artifact is generated from a configuration containing a JWT secret
- **THEN** the artifact contains `${JWT_SECRET}` and not the value

### Requirement: Images must be pinned

A renderer SHALL refuse an untagged image reference and SHALL refuse `:latest`.

#### Scenario: mutable tag
- **WHEN** a renderer is given an image ending in `:latest`
- **THEN** it raises an error and writes no artifact

### Requirement: Doctor classifies failures and does not claim to fix them

`doctor` SHALL map each unhealthy component to a failure class and SHALL report every
remediation as not automated.

#### Scenario: Nexus safety mode
- **WHEN** the Nexus detail indicates safety mode
- **THEN** the failure class is `nexus-safety-mode`
- **AND** the first suggested step concerns chain sync

#### Scenario: watch mode
- **WHEN** `doctor --watch` polls and the component states are unchanged
- **THEN** the poll is reported as unchanged

### Requirement: The client support boundary is documented

The repository SHALL document which inputs the client provides and which assets Conxian
provides, and SHALL NOT claim to provide an image that is not published.

#### Scenario: unpublished image
- **WHEN** the boundary document describes the Gateway image
- **THEN** it states the image is owner-side and not yet published

### Requirement: Placeholder images are named, never silent

A gate SHALL report every placeholder image in `docker-compose.yml` and SHALL fail when
a caller asserts that only real images are acceptable.

#### Scenario: strict mode
- **WHEN** `CONXIAN_REQUIRE_REAL_IMAGES=1` and a placeholder remains
- **THEN** the gate fails and lists each placeholder with its override variable

### Requirement: The installer core has one source of truth

The dashboard copy of the installer SHALL be generated from the CLI package, and CI
SHALL fail when the copy is stale.

#### Scenario: stale copy
- **WHEN** the canonical installer changes and the dashboard copy is not regenerated
- **THEN** `check:installer-core-sync` fails and names both paths

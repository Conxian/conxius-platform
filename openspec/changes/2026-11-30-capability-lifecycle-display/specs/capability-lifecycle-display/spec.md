# Capability Lifecycle Display

## ADDED Requirements

### Requirement: Four lifecycle states are displayed separately

The control plane SHALL resolve every capability claim to exactly one lifecycle state
and SHALL render `known`, `configured`, `healthy`, and `production-supported`
separately. States SHALL NOT be merged into a single availability indicator.

#### Scenario: capability declared in the taxonomy only
- **WHEN** a registry record declares lifecycle state `known`
- **THEN** it renders in the Known group
- **AND** it SHALL NOT be described as available, healthy, or supported

#### Scenario: provider reports runtime registration
- **WHEN** a claim declares `healthy` with implementation and integration evidence
- **THEN** it renders in the Healthy group
- **AND** the display SHALL state that health is not production support

### Requirement: Production support requires complete, fresh, referenced evidence

A claim SHALL render as `production-supported` only when all five evidence dimensions
are `evidenced`, at least one evidence reference is present, and the observation
timestamp is within the claim's freshness bound.

#### Scenario: evidence dimension missing
- **WHEN** a claim declares `production-supported` with any dimension not evidenced
- **THEN** it renders as `unavailable`
- **AND** the display SHALL name the missing dimensions

#### Scenario: stale evidence
- **WHEN** a claim's evidence exceeds its own freshness bound
- **THEN** it renders as `unavailable` with a stale reason
- **AND** it SHALL NOT render as `production-supported` regardless of dimensions

### Requirement: Refusals are stated, not omitted

Every capability that is not production-supported SHALL carry a non-empty reason
visible to the operator.

#### Scenario: aggregate-only row
- **WHEN** a claim declares `aggregateOnly`
- **THEN** it renders as `unavailable`
- **AND** the reason SHALL state that a provider-wide total is not a capability

#### Scenario: custody declaration
- **WHEN** a claim declares `custody`
- **THEN** it renders as `unavailable`
- **AND** the reason SHALL state that the platform routes and never holds funds or keys

### Requirement: Row count is never capability count

Repeated rows for one capability identifier SHALL collapse into a single disposition,
and a duplicate SHALL NOT upgrade a claim.

#### Scenario: many evidence rows for one capability
- **WHEN** 70 rows share one `capabilityId`
- **THEN** exactly one capability is displayed
- **AND** the collapsed row count is reported

#### Scenario: duplicate claims disagree
- **WHEN** one row claims `production-supported` and another claims `known` for the same identifier
- **THEN** the displayed state is the weaker one
- **AND** the result SHALL be identical regardless of input order

### Requirement: The Bitcoin-rooted boundary is visible

Each capability SHALL declare whether it is Bitcoin-rooted, and the display SHALL count
Bitcoin-rooted and universal-chain capabilities separately.

#### Scenario: non-Bitcoin-rooted record under bitcoin-l1 scope
- **WHEN** the registry scope is `bitcoin-l1` and a record declares `bitcoinRooted: false`
- **THEN** that record SHALL be `unavailable` or `historical`
- **AND** the catalog verification SHALL fail otherwise

### Requirement: Registry absence fails closed

If the capability registry cannot be read, the display SHALL report the registry as
unavailable rather than showing an empty capability set.

#### Scenario: registry unreadable
- **WHEN** no candidate path resolves to the registry
- **THEN** the page states the registry is unavailable
- **AND** it SHALL state that this is not an empty capability set

### Requirement: Service capability relationships resolve

Each service SHALL declare the capabilities it implements plus upgrade and rollback
gates, and verification SHALL fail if a referenced capability does not resolve.

#### Scenario: fabricated capability reference
- **WHEN** a service references a capability absent from the registry
- **THEN** service catalog verification fails and names the unknown reference

#### Scenario: empty gate list
- **WHEN** a service declares an empty upgrade or rollback gate list
- **THEN** verification fails

### Requirement: A relationship never promotes a capability

A declared service capability relationship SHALL NOT change any capability's lifecycle
state.

#### Scenario: service declares a known capability
- **WHEN** a service lists a capability whose registry state is `known`
- **THEN** the capability still renders as `known`
- **AND** SHALL NOT render as `healthy` or `production-supported`

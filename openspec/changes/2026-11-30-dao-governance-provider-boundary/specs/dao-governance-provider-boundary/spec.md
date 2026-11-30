# DAO Governance Provider Boundary

## ADDED Requirements

### Requirement: Governance is a provider class, not a platform authority

The platform SHALL declare a `governance` provider class in the provider capability
manifest contract and SHALL NOT execute, author, or own governance policy.

#### Scenario: governance provider publishes a manifest
- **WHEN** a manifest declares `provider.id: governance`
- **THEN** it SHALL be accepted for structural validation
- **AND** it SHALL fail closed on taxonomy unless an accepted taxonomy version is pinned
  in `platform/provider-taxonomy.lock.json`

#### Scenario: platform is asked to hold a governance parameter
- **WHEN** a request supplies no quorum, voting weight, delegation rule, or proposal
  threshold
- **THEN** the platform SHALL NOT apply a default
- **AND** the capability SHALL render `unavailable` with a reason naming the missing
  client-owned input

### Requirement: Governance capabilities are declared with an honest disposition

The capability registry SHALL declare governance capabilities, and every governance
capability that involves execution or custody SHALL be `unavailable` with a note stating
that the boundary is provider-owned.

#### Scenario: execution capability requested
- **WHEN** the registry is read for `governance.execute`
- **THEN** the disposition SHALL be `unavailable`
- **AND** the note SHALL state that execution is provider-owned and never a platform
  capability

#### Scenario: non-Bitcoin-rooted governance under bitcoin-l1 scope
- **WHEN** a governance capability declares `bitcoinRooted: false` while the registry
  scope is `bitcoin-l1`
- **THEN** it SHALL be `unavailable` or `historical`
- **AND** it SHALL NOT be promotable regardless of provider evidence

### Requirement: A governance record is binding only with provider, digest, signature, and anchor

A governance action SHALL be rendered as binding only when it carries a provider
identity, a content digest over the proposal, a valid signature, and an anchor naming a
chain family and height.

#### Scenario: record without an anchor
- **WHEN** a governance record has no `anchor`
- **THEN** it SHALL render `unavailable`
- **AND** it SHALL NOT render as passed, final, or executed

#### Scenario: replayed or expired action
- **WHEN** an action reuses a seen nonce or its `expiresAt` has passed
- **THEN** it SHALL be rejected
- **AND** no tally SHALL change

### Requirement: The platform does not present a proposal it may not own

Any governance surface SHALL refuse to display a proposal whose subject is platform-owned
economic policy, and SHALL report the refusal rather than hiding the surface.

#### Scenario: no governance provider configured
- **WHEN** no governance provider is configured
- **THEN** the voting surface SHALL render `unavailable` with a reason
- **AND** it SHALL record no vote
- **AND** it SHALL NOT display a hardcoded proposal

#### Scenario: proposal asserts a prohibited platform economic policy
- **WHEN** a proposal would establish a fee, yield, treasury allocation, or trading
  policy as platform behaviour
- **THEN** the surface SHALL refuse to present it as a platform decision
- **AND** SHALL state that the subject belongs to a client or protocol owner

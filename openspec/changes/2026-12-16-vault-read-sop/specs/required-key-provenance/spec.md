## ADDED Requirements

### Requirement: Every required key has a classified provenance

A key is required when its value is empty in `.env.schema` or `.env.production.schema`. Every
required key MUST appear in `platform/vault-keys.json` and MUST be classified as exactly one of
`secret` or `config`.

A `secret` entry MUST name a read path inside the vault scope declared in the inventory, and its
`extract` selector MUST equal the key name. A `config` entry MUST state why the value is not a
credential and MUST NOT claim a Vault read path.

#### Scenario: Required key is unclassified

- **WHEN** a key is empty in either schema file
- **AND** that key has no entry in `platform/vault-keys.json`
- **THEN** `check:vault-read-sop` MUST fail
- **AND** the failure MUST name the key

#### Scenario: Entry outlives its key

- **WHEN** an inventory entry names a key that no schema file marks required
- **THEN** `check:vault-read-sop` MUST fail
- **AND** the failure MUST report the entry as drift

#### Scenario: Secret names a path outside the vault

- **WHEN** a `secret` entry names a path that does not match the inventory's declared vault scope
- **THEN** `check:vault-read-sop` MUST fail
- **AND** the failure MUST name the key and the path

#### Scenario: Configuration claims a Vault read path

- **WHEN** a `config` entry carries a Vault path
- **THEN** `check:vault-read-sop` MUST fail
- **AND** it MUST NOT treat the entry as satisfied

#### Scenario: SOP prose and inventory disagree

- **WHEN** an inventory key is absent from the SOP prose
- **THEN** `check:vault-read-sop` MUST fail

### Requirement: An inoperable vault fails closed and says so

The inventory MUST record whether the vault is operable. While it is not, the inventory MUST
state the prerequisite that would make it operable, and the SOP MUST reproduce that prerequisite
verbatim.

A documented read path MUST NOT be presented as working when no key material exists behind it.

#### Scenario: Vault marked inoperable without a prerequisite

- **WHEN** the inventory marks the vault inoperable
- **AND** records no prerequisite
- **THEN** `check:vault-read-sop` MUST fail

#### Scenario: Prerequisite is not disclosed in the SOP

- **WHEN** the inventory records a prerequisite
- **AND** the SOP does not state it verbatim
- **THEN** `check:vault-read-sop` MUST fail

### Requirement: Key material is never emitted

The SOP MUST require that a secret read from the vault is never echoed, logged, or written to a
file, and that a harness needing a key either mints a fixture for a process it launches itself
or reads the real value through the documented path.

A truncated value is not an exception: a prefix of a credential is a credential.

#### Scenario: Fixture is treated as a required key

- **WHEN** a value is a local-harness fixture rather than a credential
- **THEN** it MUST be recorded in the inventory's `notKeys` list with the reason
- **AND** it MUST NOT be added to the secret inventory

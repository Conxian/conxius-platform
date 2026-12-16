## ADDED Requirements

### Requirement: Required status checks are enforced by a bypass-free ruleset

A required status check MUST be enforced by at least one active ruleset that covers the
protected branch and carries no bypass actor. A ruleset MUST NOT carry both
`required_status_checks` and a non-empty `bypass_actors` list.

A ruleset bypass applies to the entire ruleset, not to a single rule. A bypass on a ruleset
that carries required checks therefore makes those checks advisory for the bypassing actor,
regardless of how the bypass is described in comments or documentation.

#### Scenario: Checks and bypass share a ruleset

- **WHEN** an active ruleset covers `refs/heads/main`
- **AND** that ruleset carries `required_status_checks`
- **AND** that ruleset carries at least one bypass actor
- **THEN** the branch protection contract MUST report a violation
- **AND** the violation MUST name the ruleset and the bypass actor

#### Scenario: Mandatory context is only enforced by a bypassable ruleset

- **WHEN** a context is listed as mandatory
- **AND** no active bypass-free ruleset covering the branch requires it
- **THEN** the contract MUST report that context as unenforced

#### Scenario: Rulesets cannot be read

- **WHEN** the ruleset API cannot be read, including for missing credentials
- **THEN** the contract MUST report the configuration as unverified and fail
- **AND** it MUST NOT report compliance

### Requirement: The promotion merge decision waits for the check rollup

The promotion automation MUST read the check-run rollup for the exact candidate revision
before calling a merge endpoint, and MUST NOT merge unless every required check is complete
and successful.

#### Scenario: A required check is failing

- **WHEN** any check run for the candidate revision concluded `failure`
- **THEN** the automation MUST NOT merge
- **AND** it MUST fail with the failing check names

#### Scenario: A required check is still running

- **WHEN** a required check run has no conclusion
- **THEN** the automation MUST wait
- **AND** it MUST fail if the rollup does not reach a successful state within its bound

#### Scenario: A check was cancelled or marked stale

- **WHEN** the newest run for a check concluded `cancelled` or `stale`
- **THEN** the automation MUST treat it as a failure, not as a pending or passing run

#### Scenario: An older run is superseded

- **WHEN** a check name has more than one run
- **THEN** only the newest run for that name MUST decide the outcome

### Requirement: The generated pack satisfies the promotion gate by construction

The promotion body generator and the promotion policy gate MUST be bound by a test that
renders the generated body and runs it through the gate.

#### Scenario: The gate gains a required field

- **WHEN** the gate requires a field the generator does not emit
- **THEN** the binding test MUST fail

#### Scenario: The template changes shape

- **WHEN** the rendered body differs from the recorded pre-change template
- **THEN** the golden-body test MUST fail, unless the change is the declared addition of a
  required field

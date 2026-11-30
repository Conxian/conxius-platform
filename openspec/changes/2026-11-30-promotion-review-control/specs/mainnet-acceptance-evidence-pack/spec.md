## ADDED Requirements

### Requirement: Mandatory fields record absence explicitly

Every mandatory field in the evidence pack MUST be present. When a field cannot be evidenced, it
MUST be recorded with the literal token `MISSING` followed by a reason.

Omitting a mandatory field is a spec violation. An absent field reads as "not applicable"; a field
recorded as `MISSING` reads as "required and unavailable". Only the second is truthful when a
promotion proceeds without the evidence the field asks for.

`Required approvers (CODEOWNERS) who signed off` is subject to this rule. A pack that records
`MISSING` for approvers MUST NOT be described as reviewed or as a complete pack.

#### Scenario: Reviewer sign-off unavailable

- **WHEN** a promotion is prepared and no code owner has approved it
- **THEN** the pack MUST record `Required approvers (CODEOWNERS): MISSING — <reason>`
- **AND** the promotion gate MUST report that field as missing rather than pass silently
- **AND** the promotion MUST NOT be described as reviewed

#### Scenario: Approver field omitted

- **WHEN** a pack omits the approver field entirely
- **THEN** the promotion gate MUST reject the pack

## MODIFIED Requirements

### Requirement: Evidence pack content

The promotion metadata section MUST include `Required approvers (CODEOWNERS) who signed off`,
recorded with the token `MISSING` plus a reason when no code owner approved the candidate. Every
other field listed in the base specification is unchanged.

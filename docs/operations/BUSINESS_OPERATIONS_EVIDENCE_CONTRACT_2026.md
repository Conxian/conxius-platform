# Business Operations Evidence Contract — 2026

> **Status:** active. Adopted in response to
> [#1552](https://github.com/Conxian/conxius-platform/issues/1552).
> Parent: `Conxian/conxian-business#1695`. Governance: `Conxian/.github#43`.

## Purpose

This repository is a control plane. It holds no customer records, no payment data, no
contracts, and no revenue figures. That makes it the easy case for an evidence
contract — and also the one where over-claiming is most tempting, because "the probe
returned 200" feels like proof.

This document records the contract as applied here, the current work-item inventory,
and the boundaries that must not be crossed.

## The work-item contract

Every material work item in this repository states all eight fields:

| Field | What it must say |
| --- | --- |
| **Outcome** | The observable change, not the activity |
| **Priority / impact** | Label, plus why that label |
| **Owner** | Who decides, not who is assigned |
| **Dependencies** | Blocking issues, in any repository |
| **Next action** | The single next step |
| **Evidence boundary** | What this repository can and cannot prove |
| **Acceptance** | Measurable, and distinguishable from "merged" |
| **State** | One of the states below |

## State vocabulary

These are distinct and must not be collapsed:

`planned` → `implemented` → `tested` → `merged` → `deployed` → `operational` → `accepted`

A label, a merge, a healthy probe, or a closed issue proves **only** its own state.
Specifically:

- A merge does **not** prove deployment.
- A 200 from `/api/v1/health` does **not** prove production qualification.
- A closed issue does **not** prove customer adoption, entitlement, revenue, or SLA
  acceptance.
- A green CI run does **not** prove the client can use the artifact.

## Current inventory (2026-11-30)

| Issue | Class | Canonical? | State | Evidence boundary |
| --- | --- | --- | --- | --- |
| #1426 | Platform capability ingestion | Yes | merged (#1660) | Contract + validator proven locally; no provider has published a pinned taxonomy, so **zero** capabilities are production-supported |
| #1450 | Static catalog / Orbit reconciliation | Yes | merged (#1660, #1662) | Reconciliation is enforced by gate; Orbit is historical, not deleted |
| #1555 | Client self-hosting / CLI | Yes | implemented, partially blocked | CLI delivered and tested; **OCI images do not exist** — owner-side |
| #1552 | This contract | Yes | implemented | Governance text only; no runtime claim |
| #1625 | Treasury dashboard | Deferred | planned, blocked | Depends on a deployed market vault and provisioned multisigs, neither of which exists. Treasury is outside the platform boundary. |
| #1167 | Protocol handoff / authority | Deferred to owner | open | Owner/legal decision, not agent-executable |
| #1168 | Founder rights / revenue routing | Deferred to owner | open | Research + legal, not agent-executable |

### Linking rules applied

- Implementation and verification stay in this repository; business impact links out
  to Business #1695.
- No mirror issues were created. Existing issues were reconciled in place.
- Closed historical records were not rewritten.

## Evidence, support, and privacy boundaries

**What this repository may hold:**

- Capability declarations and their refusal reasons.
- Diagnostic definitions, remediation guidance, and gate results.
- Sanitized service-catalog metadata (repository names, runtime, contracts).

**What this repository must never hold:**

- Customer identities, communications, contracts, or negotiated prices.
- Payment, tax, or treasury data.
- Credentials, tokens, or key material — including in test fixtures and docs.
- Production database contents.

**What the platform may claim:**

- That a gate passed, and what that gate checks.
- That a capability is `known` / `configured` / `healthy` / `production-supported`,
  with the evidence behind that classification.
- That an artifact does not exist.

**What the platform may not claim:**

- That a client is operational.
- That a placeholder image is a working service.
- That zero production-supported capabilities is a defect. It is the correct result
  while no provider taxonomy is pinned.

## Verification recorded for this adoption

| Check | Result |
| --- | --- |
| Open issue/PR inventory reviewed | 7 open issues, 1 open PR at review time |
| Business-linked items linked, not duplicated | Yes — table above |
| Contract applied to a representative issue | #1555 (all eight fields present in its body and in this record) |
| Boundaries confirmed | Yes — §"Evidence, support, and privacy boundaries" |
| Secret material in this document | None |

## What this document cannot do

It cannot make a claim true. It records which claims are permitted and which are not.
If an issue body contradicts this table, the issue is wrong — or this table is stale,
and the fix is to correct whichever is inaccurate, not to soften the vocabulary.

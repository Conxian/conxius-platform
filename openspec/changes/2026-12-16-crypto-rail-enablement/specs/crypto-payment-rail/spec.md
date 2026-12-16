## ADDED Requirements

### Requirement: The payment rail disposition is derived from recorded observations

`platform/crypto-rail.evidence.json` MUST record every observation of the payment rail with the
environment it was taken in (`local` or `production`), the discovery status for `l402` and
`x402`, the selected backend and its state, the probe route and HTTP status, and whether
settlement is qualified.

The top-level `disposition` MUST equal the disposition derived from the most recent
`production` observation: `qualified` when settlement is qualified, `armed-unqualified` when
the backend is armed, and `unavailable` otherwise.

#### Scenario: Disposition contradicts the evidence
- **WHEN** the evidence records a production backend that is not armed
- **AND** the file declares `disposition: armed-unqualified`
- **THEN** `check:crypto-rail` fails and names the observation that contradicts the claim

#### Scenario: No production observation exists
- **WHEN** every observation is tagged `local`
- **THEN** `check:crypto-rail` fails, because a sell-side disposition needs a production measurement

### Requirement: An armed claim must show a probe past the backend refusal

An observation whose `backend.state` is `armed` MUST record a probe that did not return
`503 lightning_backend_unavailable`. An observation whose state is `disarmed` MUST record
`503` with that code, and MUST carry at least one reason.

#### Scenario: Armed claim backed by the refusal
- **WHEN** an observation claims `armed`
- **AND** its probe records `503` with `lightning_backend_unavailable`
- **THEN** `check:crypto-rail` fails

#### Scenario: Disarmed claim without evidence
- **WHEN** an observation claims `disarmed`
- **AND** its probe records `200`
- **THEN** `check:crypto-rail` fails

### Requirement: Settlement is never qualified without a verified preimage

An observation MUST NOT set `settlement.qualified` to `true` unless its backend state is `armed`
and it sets `settlement.preimageVerified` to `true`. A `qualified` disposition MUST have been
observed within `maxArmedEvidenceAgeSeconds`, so an arming claim cannot outlive its measurement.

#### Scenario: Arming reported as settlement
- **WHEN** an observation claims `settlement.qualified` without `preimageVerified`
- **THEN** `check:crypto-rail` fails

#### Scenario: Qualified claim has decayed
- **WHEN** the latest production observation is older than `maxArmedEvidenceAgeSeconds`
- **AND** the disposition is `qualified`
- **THEN** `check:crypto-rail` fails

### Requirement: The evidence never carries a wallet credential

The evidence file MUST NOT contain a `nostr+walletconnect://` URI, because the URI carries the
wallet secret in its query string.

#### Scenario: Wallet URI committed in evidence
- **WHEN** the evidence contains a wallet-connect URI
- **THEN** `check:crypto-rail` fails before parsing the document

### Requirement: The rail contract names the measured boot values

`requiredEnvironment.boot` MUST equal the set the gateway refuses to start without:
`API_TOKEN`, `OFFLINE_QUEUE_SECRET`, `SETTLEMENT_INGRESS_SECRET`. The evidence MUST also name
`NWC_URI` as the node-free Lightning backend and `STRIKE_API_KEY` as its alternative, so the
node-free options cannot be lost from the record again.

#### Scenario: Boot contract drifts from the gateway
- **WHEN** `requiredEnvironment.boot` omits or adds a value
- **THEN** `check:crypto-rail` fails and prints the expected set

### Requirement: The probe refuses to guess

`scripts/crypto_rail_probe.py` MUST exit `2` when the protected route answers `401` or `403`
(authentication precedes the payment challenge) or `400` (the request was rejected before an
invoice was attempted), and MUST NOT emit an observation in either case.

#### Scenario: Probe without a token
- **WHEN** the protected route answers `401`
- **THEN** the probe exits `2`, records nothing, and says a token is required

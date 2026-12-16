# The crypto payment rail must be a measured fact, not a roadmap claim

## Problem

The platform can take Lightning payments through L402 with no fiat rail, no locally synced
Bitcoin node and no operator-run lnbits instance: `NWC_URI` selects Nostr Wallet Connect and
`STRIKE_API_KEY` selects hosted invoices. That was not written down anywhere, and the tracker
said the opposite.

`conxian-business#2299` recorded "Lightning — DOWN" as a blocking gate. That statement is true
of exactly one of the three backends: the lnbits path, which needs bitcoind to finish its
initial block download. Reading it as "Lightning cannot be enabled" is wrong, and it caused the
crypto rail to be treated as blocked behind the fiat rail that the operator is deliberately
holding back.

The second problem is the opposite failure. Nothing stopped anyone from writing "we take
Lightning payments" into a document, an offer, or an issue. There was no artifact that recorded
what a deployment actually answered, so a claim and a measurement looked identical.

Both failures are the same missing thing: no evidence contract for the payment rail.

## What was measured

The gateway was built from `main@2e15a5a` with the repository Dockerfile and run locally.

- The boot contract is three values, named by the gateway when absent:
  `SETTLEMENT_INGRESS_SECRET`, `OFFLINE_QUEUE_SECRET`, `API_TOKEN`.
- `/.well-known/l402` answers `200` and `/.well-known/x402` answers `200` while reporting
  `deprecated: true` and `canonical_rail: "l402"`.
- With no `NWC_URI` the backend logs `fail-closed default (NWC_URI unset)` and the protected
  route answers `503 lightning_backend_unavailable`.
- With a well-formed `NWC_URI` the backend logs `NWC (Nostr Wallet Connect) relays=1` and the
  protected route answers `504 lightning_backend_timeout` — it reached the invoice step and
  failed only because the relay host was deliberately not real.
- Production serves nothing: both hostnames return `503 upstream-unavailable` and the
  Cloudflare tunnel `conxian-gateway-do` reports `status=down` with 0 connections.

So the rail is wired and selectable by configuration, and no deployment has proven a settled
payment.

## Change

1. `platform/crypto-rail.evidence.json` records the observations above, including the
   production reachability failure, and carries the disposition they support.
2. `scripts/verify_crypto_rail.py` (`check:crypto-rail`, wired into the lifecycle gates)
   validates the evidence and derives the disposition from it. It refuses an armed claim that
   is backed by the backend refusal, a disarmed claim that does not show it, a qualified claim
   without a verified preimage, a qualified claim that has decayed past
   `maxArmedEvidenceAgeSeconds`, and a disposition that contradicts the latest production
   observation. It also fails if a wallet-connect URI appears in the file.
3. `scripts/crypto_rail_probe.py` performs the live measurement and emits an observation, so
   updating the evidence is a command rather than an edit. It exits `2` instead of guessing
   when the route answers `401`/`403` or `400`.
4. `docs/operations/CRYPTO_RAIL_ENABLEMENT_2026.md` records the rail, the boot contract, the
   three backends, and the difference between armed and qualified.

## Impact

The disposition becomes `unavailable` until a production probe says otherwise, which is the
true state. Arming Lightning does not make `managed-gateway` sellable: that offer still needs
`deploy-orchestrate`, `monitor-control` and `verify-deployment` to carry `production-supported`
evidence, and `platform/derived-offers.json` keeps it unavailable. This change separates the
two gates instead of conflating them.

No payment behaviour changes. No secret is added to the repository.

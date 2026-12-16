# Crypto payment rail: what is wired, what is armed, what is proven

The gateway can take Lightning payments without a fiat rail, without a locally synced
Bitcoin node, and without an operator-run lnbits instance. This document records what was
measured on 2026-12-16 by building and running the gateway, and the gate that keeps the
claim honest afterwards.

Owner: platform. Gate: `scripts/verify_crypto_rail.py` (`check:crypto-rail`). Evidence:
`platform/crypto-rail.evidence.json`. Gap: G-90.

## The rail

`/.well-known/l402` is the canonical rail. `/.well-known/x402` still answers, but reports
`deprecated: true` and names `canonical_rail: "l402"`.

L402 is a bearer credential, not a session: the gateway answers an unpaid request with

```
WWW-Authenticate: L402 macaroon="<base64>", invoice="<bolt11>"
```

and the client returns `Authorization: L402 <base64>:<hex-preimage>`. The macaroon is signed
by a server root key and commits to the payment hash; the preimage proves payment because
`sha256(preimage) == payment_hash`. Verification needs no server-side state, so it survives a
restart and a replica change.

## The boot contract

The gateway refuses to start without three values and names each missing one:

| Value | Purpose |
|---|---|
| `SETTLEMENT_INGRESS_SECRET` | signing material for the settlement ingress path |
| `OFFLINE_QUEUE_SECRET` | encryption key for the offline queue |
| `API_TOKEN` | legacy operator bearer (`CONXIAN_GATEWAY_AUTH_TOKEN` also accepted) |

None of these is a payment credential. A missing one is a boot failure, not a degraded mode:

```
gateway configuration is incomplete (3 problem(s)); set every value below:
```

## Arming Lightning

The backend is selected by configuration alone. Three options, in order of preference for a
crypto-only deployment:

| Backend | Selected by | Needs a node? |
|---|---|---|
| Nostr Wallet Connect (NIP-47) | `NWC_URI=nostr+walletconnect://<pubkey>?relay=<wss-url>&secret=<hex>` | **No.** Any NWC-capable wallet: Alby Hub, Phoenix, Zeus, LNbits, BTCPay. |
| Strike hosted invoices | `STRIKE_API_KEY` | **No.** Custodial third party; it holds what it receives. |
| lnbits | `LNBITS_*` | **Yes.** This is the only option that needs a synced node, and the one that was reported "down". |

The subscription/invoice lane reads `STRIKE_API_KEY` first and falls back to the lnbits
backend. The x402/L402 lane reads `NWC_URI` and otherwise keeps the fail-closed default.

An `NWC_URI` carries the wallet secret in its query string. It is never logged by the gateway
and must never be committed; the gate fails if the string appears in the evidence file.

## What was measured

Built from `main@2e15a5a` with the repository Dockerfile
(`cargo build --release --locked --bin gateway`, 183 MB) and run locally.

| Probe | Result |
|---|---|
| `GET /api/v1/health` | `200 {"service":"conxian-gateway","status":"ok"}` |
| `GET /.well-known/l402` | `200`, canonical macaroon + preimage contract |
| `GET /.well-known/x402` | `200`, `deprecated: true`, `canonical_rail: "l402"` |
| boot with no `NWC_URI` | log: `Lightning settlement backend: fail-closed default (NWC_URI unset)` |
| `POST /api/v1/settle`, no backend | `503 lightning_backend_unavailable` |
| boot with a well-formed `NWC_URI` | log: `Lightning settlement backend: NWC (Nostr Wallet Connect) relays=1` |
| `POST /api/v1/settle`, NWC armed | `504 lightning_backend_timeout` |

The 504 is the important measurement. The request passed the backend refusal and reached the
invoice step; it timed out only because the relay host was deliberately not real. That proves
the rail is wired and selectable by configuration. It does **not** prove a settled payment.

## Dispositions

The gate derives one of three, from the most recent **production** observation:

| Disposition | Meaning |
|---|---|
| `unavailable` | No production backend is armed. Nothing can be paid. |
| `armed-unqualified` | A production backend issues invoices, but no preimage has been verified, so settlement is unproven. |
| `qualified` | A production probe verified a preimage. This claim decays after `maxArmedEvidenceAgeSeconds`. |

An `armed` claim must be backed by a probe that got past `lightning_backend_unavailable`. A
`disarmed` claim must show that refusal. `settlement.qualified` additionally requires
`settlement.preimageVerified: true`, so arming alone can never be reported as settlement.

## Current state

`disposition: unavailable`. Production is not serving at all: both `api.conxian-labs.com` and
`gateway.conxian.org` proxy to `gateway-origin.conxian-labs.com` and return
`503 upstream-unavailable`, and the Cloudflare tunnel `conxian-gateway-do` reports
`status=down` with 0 connections. Locally the rail was armed and answered, which is why the
local observations are recorded and the production one is not.

## Recording a measurement

```bash
python3 scripts/crypto_rail_probe.py \
    --base-url https://api.conxian-labs.com \
    --environment production \
    --deployment "gateway node, NWC armed" \
    --api-token "$API_TOKEN" \
    --out /tmp/observation.json
```

Append the observation to `observations` in `platform/crypto-rail.evidence.json`, update
`disposition` to what the probe supports, then run `python3 scripts/verify_crypto_rail.py`.

The probe exits `2` rather than guessing when the route answers `401`/`403` (authentication
precedes the payment challenge, so a token is required) or `400` (the request was rejected
before any invoice was attempted). An indeterminate probe is not evidence of arming.

## What is not proven

- **No settled payment.** No preimage has been verified against a real wallet on any
  deployment. `settlement.qualified` is false everywhere.
- **No production deployment.** The origin is down; the measurement above is local.
- **The offer is still gated separately.** `managed-gateway` requires `deploy-orchestrate`,
  `monitor-control` and `verify-deployment` to be `production-supported` with
  `independentReview` evidence. Arming Lightning does not satisfy that, and
  `platform/derived-offers.json` is right to keep the offer unavailable.

## Owner actions

1. Provide an `NWC_URI` from a wallet you control, or a `STRIKE_API_KEY`. Do not hand either to
   a third party; set it in the gateway environment only.
2. Restore an origin: power on the droplet, or run the image on any host with port 3000.
3. Run the probe with a token and record the observation, then let the gate recompute.

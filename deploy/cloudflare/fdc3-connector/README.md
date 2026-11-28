# Conxian FDC3 Connector (Cloudflare Worker)

This Worker serves the App Directory launch surface at
`https://app.conxian-labs.com/fdc3`. It is a web app, not a Desktop Agent:
an FDC3 host injects `window.fdc3` and the page registers intent listeners for
`ViewInstrument`, `ViewQuote`, `ViewOrders`, `ViewHoldings`, `ViewAnalysis`,
`ViewChart`, `ViewNews`, `ViewResearch`, `ViewContact`, `ViewProfile`, and
`StartPayment`.

## Routes

| Route | Purpose |
|---|---|
| `GET /fdc3` | Connector web app and Desktop Agent status page |
| `GET /fdc3/appd.json` | FDC3 App Directory record for `conxian.connector` |
| `GET /v2/apps` | App Directory-compatible collection |
| `GET /v2/apps/conxian.connector` | App Directory-compatible record |
| `GET /health` | Liveness and deployed version |
| `POST /fdc3/payments` | Optional Gateway proxy for `StartPayment` |

## Payment boundary

`StartPayment` validates the standard `fdc3.payment` fields and returns a
`fdc3.transactionResult`. The Worker forwards the context to the Gateway's
translation route when both secrets are present:

| Secret | Purpose |
|---|---|
| `CONXIAN_GATEWAY_FDC3_PAYMENT_URL` | Gateway endpoint, e.g. `https://<gateway>/api/v1/ingress/fdc3/payment` |
| `CONXIAN_GATEWAY_FDC3_PAYMENT_TOKEN` | `write:settlement` bearer token for that endpoint |

The Gateway route translates `fdc3.payment` into a bounded ISO 20022 `pacs.008`
routing envelope. It does not settle, move value, or assert finality; the
signed and attested settlement path remains `POST /api/v1/ingress/iso20022`.
Without the URL, `/fdc3/payments` returns `501` with a `Failed` transaction
result. Do not advertise payment settlement as live before the attested path is
configured and tested.

## Deploy

```bash
# The DNS record must exist and be proxied before the route can attach.
# Create app.conxian-labs.com as a proxied AAAA 100:: record once.

export CLOUDFLARE_API_TOKEN=...
export CLOUDFLARE_ACCOUNT_ID=...
npx wrangler@latest deploy --config deploy/cloudflare/fdc3-connector/wrangler.toml
```

After deployment:

```bash
curl -fsS https://app.conxian-labs.com/health
curl -fsS https://app.conxian-labs.com/fdc3/appd.json
```

## Deployment record

Deployed on 2026-11-28:

- Worker: `conxian-fdc3-connector`
- Version: `cd1d5e0c-ca9c-4bcd-bda5-876a34f2eedf` (Gateway proxy support)
- Proxy-support version: `a64ea233-87ca-4b45-84fa-a02f90629d68`
- Previous version: `a157c7ad-1c4a-428b-b5b8-8ad45dbc9346`
- Route: `app.conxian-labs.com/*` in zone `conxian-labs.com`
- DNS: proxied `AAAA 100::` record for `app.conxian-labs.com`
- Verified: `/health`, `/fdc3`, `/fdc3/appd.json`, and `/v2/apps` return `200`

The first few minutes after route creation can return `522`/`1104` at some
Cloudflare edges while the route propagates. Re-check before treating an
isolated failure as a Worker defect.

## Test

```bash
node --test deploy/cloudflare/fdc3-connector/worker*.test.mjs
```

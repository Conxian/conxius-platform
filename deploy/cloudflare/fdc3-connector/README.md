# Conxian FDC3 Connector (Cloudflare Worker)

This Worker serves the App Directory launch surface at
`https://app.conxian-labs.com/fdc3`. It is a web app, not a Desktop Agent:
an FDC3 host injects `window.fdc3` and the page registers intent listeners for
`ViewInstrument`, `ViewQuote`, `ViewOrders`, `ViewHoldings`, `ViewAnalysis`,
and `StartPayment`.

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
`fdc3.transactionResult`. Payment execution is disabled until the Worker has a
`CONXIAN_GATEWAY_FDC3_PAYMENT_URL` secret pointing at a Gateway endpoint that
accepts `fdc3.payment`. Without it, `/fdc3/payments` returns `501` with a
`Failed` transaction result. Do not advertise payment execution as live before
that endpoint is deployed and tested.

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

## Test

```bash
node --test deploy/cloudflare/fdc3-connector/worker.test.mjs
```

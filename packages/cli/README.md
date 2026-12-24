# @conxian/cli

The single entry command for self-hosting a Conxian stack: generate deployment
artifacts, bind your inputs, and run fail-closed diagnostics.

```bash
conxian init                  # write conxian.json (mode 0600)
conxian validate              # check the config, no network calls
conxian generate --target docker-compose \
  --gateway-image ghcr.io/conxian/conxian-gateway:0.2.0 \
  --nexus-image   ghcr.io/conxian/conxian-nexus:0.5.0
conxian env --write .env      # the values the artifacts reference
conxian preflight             # connectivity check, fails closed
conxian doctor                # diagnose failures and print remediation steps
```

The npm package is **not published** (`registry.npmjs.org/@conxian/cli` returned 404 on
2026-12-22), so `npm install -g @conxian/cli` does not work yet. Run it from a checkout:
`pnpm --filter @conxian/cli build && node packages/cli/dist/cli.js --help`.

## What you provide

| Input | Written to | Notes |
| --- | --- | --- |
| `coreDbUri` | gateway `DATABASE_URL` (legacy alias `MOR_WEBHOOK_DATABASE_URL`), nexus `DATABASE_URL` | PostgreSQL/Neon URI; the bundled `db` service uses the same credentials |
| `bitcoinRpcUrl` | gateway and nexus `BITCOIN_RPC_URL` | probed with a real `getblockcount` |
| `stacksRpcUrl` | gateway `STACKS_RPC_URL`, nexus `STACKS_NODE_RPC_URL` | the two services read different names for the same endpoint |
| `kwilDbUrl` / `kwilDbId` | nexus `KWIL_PROVIDER_URL` / `KWIL_DB_ID` | optional; omitted when unset |
| `m2mToken` | gateway `API_TOKEN` | platform-issued bearer, `cx_live_…` or `cx_test_…` |
| `gatewayJwtSecret` | `GATEWAY_JWT_SECRET` | at least 32 characters |
| `redisUrl` | gateway and nexus `REDIS_URL` | nexus fails closed without it; defaults to `redis://redis:6379/` in compose |
| `billingPricingMode` | gateway `BILLING_PRICING_MODE` | `sats` prices every plan at its own `amount_sats` and never consults a rate; `usd` needs `billingBtcUsdReference` |
| `billingBtcUsdReference` | gateway `BILLING_BTC_USD_REFERENCE` | USD per BTC; `$96,450.00` and `96450` are both accepted, as on the gateway |
| `billingBtcUsdReferenceAsOf` | gateway `BILLING_BTC_USD_REFERENCE_AS_OF` | `YYYY-MM-DD`; the gateway refuses to quote once the reference is older than 24h, so an already-stale date is rejected up front |
| `enclaveKmsKeyArn` | manifest `security.enclaveKmsArn` | advisory; no artifact depends on it |

`init` generates the rest: `SETTLEMENT_INGRESS_SECRET` and `OFFLINE_QUEUE_SECRET` (the
gateway refuses to start without them), `FIAT_WEBHOOK_SECRET` and `HMAC_SECRET` (needed
only when a fiat provider or `INFOBIP_MODE` is active, generated anyway), plus
`ADMIN_DASHBOARD_API_KEY` and the bundled database password.

`gatewaySettlementIngressSecret` must differ from `gatewayFiatWebhookSecret`: the
gateway panics when they match, so `validate` rejects it before you deploy.

**A pricing decision is required.** Without one, `indie` and `business` answer
`503 billing USD reference not configured`, because there is no rate to convert the USD
price with. `validate` refuses to generate a stack that cannot price, rather than
leaving you to discover it at the checkout. Either set `billingPricingMode: "sats"`,
or supply `billingBtcUsdReference` with its date. No rate is ever guessed: a bad or
stale reference is an error, never a default.

A dated reference expires after 24 hours by design — refresh it, or omit
`billingBtcUsdReferenceAsOf` to run undated with the gateway reporting that freshness
cannot be checked.

There is **no gateway admin key**. The gateway authenticates `/api/v1` and `/admin/v1`
with the same bearer `API_TOKEN`; the only admin credential in the stack is the
dashboard's `ADMIN_DASHBOARD_API_KEY`. The 2026 onboarding spec still lists
`GATEWAY_ADMIN_API_KEY`, which no service reads.

## What the artifacts run

| Service | Port | Health path |
| --- | --- | --- |
| gateway | 3000 (`API_PORT`) | `/api/v1/health` |
| nexus | 3000 (`REST_PORT`) | `/health` |
| admin-dashboard | 3001 (`PORT`) | — |

`generate` also sets `GATEWAY_STATE_PATH=/usr/app/gateway_state.json` on a named volume,
`GATEWAY_PERSISTENCE_MODE=exclusive-local-writer`, and
`NEXUS_ALLOW_CLEARTEXT_BIND=1` (nexus refuses a cleartext listener on a non-loopback
address otherwise — terminate TLS at a proxy in front of it).

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | A check failed |
| 2 | Usage or input error |

## Notes

- **Images must be pinned.** `generate` refuses an untagged or `:latest` reference.
- **Secrets are never inlined.** Renderers emit `${VAR}` references; only `conxian env`
  writes real values, at mode 0600.
- **`doctor` does not change anything.** Every remediation is reported as
  `automated: false`. It tells you what to check.
- **The Gateway and Nexus images are not published yet** (#1555). `generate` will pin
  whatever tag you name; it cannot make that tag real. A container image is not
  production acceptance either.
- **A pre-flight pass is connectivity evidence only.** It does not commission a service.

## Commands

| Command | Purpose |
| --- | --- |
| `init` | Write a validated client configuration |
| `validate` | Validate without touching the network |
| `env` | Print or write the environment file the targets reference |
| `generate` | Render docker-compose, NixOS, Helm, or systemd artifacts |
| `preflight` | Run the 8-point connectivity diagnostics once |
| `doctor` | Classify failures and print remediation; `--watch` to poll |

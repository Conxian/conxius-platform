# Live connectivity preflight — 2026-11-30

Scope: what is actually connected, as opposed to what the catalogues claim. Every row was
produced by a probe from this environment at 12:15–12:20 UTC. Nothing here is inferred from
documentation.

Tool: `runPreFlightDiagnostics` from `packages/cli/src/installer.ts`, the same code
`conxian preflight` runs, plus direct HTTP/TCP probes for surfaces the CLI does not cover.

## Product preflight

Command:

```
CONXIAN_GATEWAY_BASE_URL=https://api.conxian-labs.com \
CONXIAN_NEXUS_BASE_URL=https://nexus.conxian.org \
  tsx run_preflight.mts        # configFromEnv(process.env) -> runPreFlightDiagnostics
```

| Component | Status | Latency | Evidence |
| --- | --- | --- | --- |
| gateway | healthy | 578 ms | `GET /api/v1/health` → 200 `{"service":"conxian-gateway","status":"ok"}` |
| nexus | healthy | 584 ms | `GET /health` → 200 `{"status":"ok","version":"0.4.23","safety_mode":false}` |
| database | misconfigured | 0 ms | no connection URI in this environment |
| cache | misconfigured | 0 ms | no Redis URI in this environment |
| bitcoin-rpc | misconfigured | 0 ms | no RPC endpoint in this environment |
| stacks-rpc | misconfigured | 0 ms | no RPC endpoint in this environment |
| enclave | misconfigured | 0 ms | no KMS endpoint; hardware-backed signing unavailable |
| m2m-token | unauthorized | 0 ms | no `cx_live_`/`cx_test_` token available here |

`overallScore: 25`, `passed: false`. Two of eight components are proven. The remaining six are
unconfigured **in the probing environment**, which is not the same as broken — but it does mean
no claim about them can be made from this run.

The first attempt at this command crashed instead of reporting:

```
TypeError: Cannot read properties of undefined (reading 'startsWith')
```

Fixed in the same change (`m2m-token` now reports `unauthorized`).

## Surfaces the CLI does not probe

| Surface | HTTP | Latency | Body |
| --- | --- | --- | --- |
| `www.conxian-labs.com/api/health` | 200 | 222 ms | `status: healthy`, `scope: web-process`, `dependenciesVerified: false` |
| `www.conxian-labs.com/api/services` | 200 | 388 ms | `status: unverified`, `productionSupported: false`, `scope: reference-catalog` |
| `www.conxian-labs.com/api/pricing/managed` | 200 | 384 ms | managed tier descriptor |
| `bos.conxian-labs.com/api/health` | 200 | 1777 ms | `{"status":"healthy","service":"conxian-business"}` |
| `api.conxian-labs.com/api/v1/metrics` | 401 | 462 ms | exists and is gated; a token is required |

All five are reachable. The 401 on metrics is correct behaviour, not a fault, and it is worth
stating plainly because the admin dashboard's metrics adapter will read as "unavailable" until it
holds a token.

## Findings

### 1. The site reported a provider it does not run on

`www.conxian-labs.com/api/health` returned `infrastructure.provider: "Render"`. The process runs on
DigitalOcean App Platform. Fixed in `conxian-labs-site#284`; the live endpoint keeps saying
`Render` until that reaches `main` and deploys.

### 2. Droplet addresses changed, and DNS did not follow

DigitalOcean reports three droplets, all created or recreated on 2026-11-30:

| Droplet | Public IP | Status |
| --- | --- | --- |
| `conxian-app` | 206.81.26.238 | active |
| `conxian-gateway-node` | 165.22.87.84 | active |
| `conxian-lightning-node` | 167.99.129.188 | active |

`api.conxian-labs.com` is an **A record pointing at `46.101.214.172`**, which is not in the
droplet list. It answers correctly only because a Cloudflare Worker route
(`api.conxian-labs.com/* → conxian-proxy`) intercepts every request before the origin is used, and
the Worker fetches `gateway-origin.conxian-labs.com`, a Cloudflare Tunnel CNAME.

So the record is vestigial, and it is a latent hazard: remove or rename that Worker route and
traffic falls through to an address that no longer hosts anything. Either delete the A record and
let the route carry the hostname, or point it at the current droplet.

### 3. Bitcoin L1 and Lightning are not verifiable as running

Probes against `conxian-lightning-node` (`167.99.129.188`):

| Port | Result |
| --- | --- |
| 22 (SSH) | open |
| 8332 (bitcoind RPC) | timeout — firewalled |
| 8333 (bitcoind P2P) | timeout — firewalled |
| 9735 (lightningd) | connection refused — nothing listening |
| 8080 | timeout |

A refused connection on 9735 means nothing is bound to the port, so `lightningd` is not running.
The timeouts on 8332/8333 are consistent with the managed firewall dropping everything except SSH,
so `bitcoind` cannot be confirmed or denied from outside. Operator SSH access is not available from
this environment, so this cannot be resolved here.

This matters because every `bitcoinRooted` claim in `schemas/capabilities.json` is a claim about a
node that this run could not reach.

### 4. Database connectivity is unproven

The reachable Neon organization lists four projects, all PostgreSQL 18, with no endpoint host
exposed to the API listing used here. No TCP probe could be performed, so the `database` component
stays `misconfigured`. It must not be reported as healthy on the strength of a well-formed URI —
`runPreFlightDiagnostics` already refuses to do that, which is the correct design.

## What this run changes

| Item | Change |
| --- | --- |
| preflight crash on missing token | fixed, `packages/cli` (3 tests) |
| site provider claim | fixed, `conxian-labs-site#284` |
| offer availability gate | narrowed to two gates, `conxian-labs-site#284` |
| offer derivation published | `platform/derived-offers.json`, `conxius-platform#1740` |
| stale `api` A record | recorded here, owner-side DNS change |
| lightning/bitcoin not verifiable | recorded here, owner-side host access |

Nothing in this run promotes a capability. The estate is 2/8 on the product preflight and the
customer-facing surfaces are honest about it, which is the intended state.

## Verified after deployment (12:38–12:57 UTC)

The fixes in this run were promoted and deployed, then re-probed. Recording the outcome separately
from the findings above, because "merged" and "live" are different claims.

`conxian-labs-site#288` (staged→main) merged 12:38Z. Deployment `83053159` (`force_build: true`)
finished 12:56Z. Six consecutive probes of `https://www.conxian-labs.com/api/health`:

```
infrastructure: {"status":"unverified","provider":"digitalocean-app-platform"}
```

`unverified` remains correct: a process can read its own `HOSTING_PROVIDER` value but cannot prove
the host it runs on, so it must not claim to. The defect was naming a host it does not run on.

The two-gate offer boundary also holds end to end. `GET /api/pricing/managed`:

```json
{"id":"managed","pricingStatus":"reference-only","availability":"unavailable",
 "productionSupported":false,"blockedBy":"billing-rail-unconfigured",
 "platformOffer":{"id":"managed-gateway","availability":"unavailable",
   "source":"https://raw.githubusercontent.com/Conxian/conxius-platform/dev/platform/derived-offers.json",
   "evidenceStatus":"verified","error":null},
 "qualificationRequired":["payment","entitlement","runtime-provisioning"]}
```

The site read `platform/derived-offers.json` successfully (`evidenceStatus: verified` describes the
read, not the offer) and still refuses to sell the tier, because the artifact reports
`managed-gateway: unavailable` and no billing rail is configured. Either gate alone is sufficient to
block; both are closed.

## Deployment gotcha: `ACTIVE` does not mean "built"

Three `PUT /v2/apps/{id}` spec updates each produced a deployment that reached `ACTIVE` without
building anything. The API is explicit once asked for logs:
`cannot get build logs for deployments with all components log task status skipped`. The previous
image kept serving, so the health endpoint continued to report the old code and a phase-watcher would
have concluded the deploy had worked.

Only `POST /v2/apps/{id}/deployments` with `{"force_build": true}` rebuilds from the branch. During
the rolling cutover, probes alternate between old and new instances for about a minute, so a single
probe is not evidence either.

## Owner-side follow-up

Findings 1–3 above (stale `api` A record, unverifiable Bitcoin/Lightning node, no database
reachability path) are tracked in `#1746` with the specific actions required. They are unchanged by
this deployment.

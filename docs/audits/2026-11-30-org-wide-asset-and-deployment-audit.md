# Org-Wide Asset & Deployment Audit — 2026-11-30

**Scope**: every deployable asset across the 15 `Conxian/*` repositories and every live
hostname, droplet, tunnel, database, and pipeline that is supposed to serve them.

**Evidence boundary.** Everything below was measured on 2026-11-30 between 01:25 and 01:45
UTC from this control-plane repository. Sources: GitHub REST API, DigitalOcean API,
Cloudflare API, Neon API, Render API, `registry.npmjs.org`, and live HTTP probes of every
public hostname. **No SSH access to any droplet was available** (all three reject the
available key), so container-level detail on the droplets is inferred from HTTP behaviour
and is marked as such. Where I could not verify something, it says so.

**Headline.** Six of sixteen public hostnames are alive. Five Render services are all
suspended. Ten deploy workflows were checked and **every one is failing**. Nothing in this
organisation currently reaches production through automation — the live surfaces were put
there by hand.

---

## 1. Asset inventory

### 1.1 Application assets in this repository

| Asset | Path | Runtime | Deployed? |
|---|---|---|---|
| `admin-dashboard` | `services/admin-dashboard` | Next.js | **No** |
| `admin-pulse-bos` | `services/admin-pulse-bos` | React library | Consumed at build time |
| `elizaos-plugin-conxian` | `services/elizaos-plugin-conxian` | Node library | **Not published** (npm 404) |
| `@conxian/cli` | `packages/cli` | Node CLI | **Not published** (npm 404) |

The control-plane dashboard — the actual UI for this platform — **has never been
deployed**. It builds, it has a Dockerfile, it passes 445 tests, and no hostname serves it.
`control.conxian-labs.com` redirects to BOS, not to the dashboard.

### 1.2 Compose service reality

`docker-compose.yml` declares 9 services. The gate reports 5 placeholders:

| Service | Declared image | Real? |
|---|---|---|
| `gateway` | `${GATEWAY_IMAGE:-nginx:1.27-alpine}` | **No** — placeholder |
| `nexus` | `${NEXUS_IMAGE:-nginx:1.27-alpine}` | **No** — placeholder |
| `admin-dashboard` | builds locally | Real |
| `bisq-node` | `nginx:1.27-alpine` | **No** — placeholder |
| `rgb-node` | `nginx:1.27-alpine` | **No** — placeholder |
| `bitvm-node` | `nginx:1.27-alpine` | **No** — placeholder |
| `db` | `postgres:19-alpine` | Real |
| `redis` | `redis:7-alpine` | Real |
| `prometheus` / `grafana` | pinned | Real |

**No Gateway or Nexus OCI image has ever been published.** The Gateway's
`container-init.yml` runs `docker build --tag conxian-gateway:init .` purely to smoke-test
the image, then discards it. Deployment ships a **binary** via
`scripts/deploy-sovereign.sh`. So #1555 item 1 is genuinely unbuilt, not merely unverified.

### 1.3 Organization repositories

15 repositories. Deployable-artifact probe per repo:

| Repo | Role | Dockerfile | Compose | Deploy workflow |
|---|---|---|---|---|
| `conxius-platform` | platform spine | No | Yes | `release.yml` |
| `conxian-gateway` | gateway execution | **Yes** | Yes | `deploy.yml`, `release.yml` |
| `conxian-nexus` | observation/proof | **Yes** | Yes | `release.yml` |
| `conxian-business` | business + protocol | **Yes** | Yes | `publish-bos-image.yml`, `deploy-docs.yml` |
| `conxian-labs-site` | public site | No | No | `deploy.yml` |
| `conxian-org-site` | org site | **Yes** | No | none |
| `conxius-wallet` | wallet provider | No | No | `deploy-proxy.yml`, `android-release.yml` |
| `lib-conxian-core` | core library | No | No | `crates-publish.yml` |
| `conxius-enclave-sdk` | enclave SDK | No | No | `release-strict.yml` |
| `conxian_market` | market surface | No | No | `publish.yml` |
| `conxian-tenant0-access` | tenant access | No | No | none |
| `.github` | governance | No | No | `deploy-docs.yml` |
| `.github-private` | private governance | No | No | none |
| `conxian.github.io` | archived | No | No | — |
| `conxius-orbit` | archived (404) | No | No | — |

---

## 2. Live state

### 2.1 Public hostnames — 16 probed

**Alive (6)**

| Hostname | Code | Serving |
|---|---|---|
| `api.conxian-labs.com` | 200 `/api/v1/health` → `{"status":"ok"}`, version **0.1.5** | Gateway on droplet |
| `gateway.conxian.org` | 200 same origin | Gateway on droplet |
| `bos.conxian-labs.com` | 307 → `/sign-in`; `/api/health` 200 `healthy` | BOS on droplet via tunnel |
| `tenant0.conxian-labs.com` | 307 | Tenant0 via tunnel |
| `app.conxian-labs.com` | 302 | FDC3 connector Worker |
| `intake.conxian-labs.com` | 404 at root (alive) | Intake Worker |

**Dead (10)**

| Hostname | Code | Cause |
|---|---|---|
| `conxian.org` | 503 | Render suspended (`x-render-routing: suspend`) |
| `www.conxian.org` | 503 | Render suspended |
| `nexus.conxian.org` | 503 | Render suspended |
| `docs.conxian.org` | 503 | Render suspended |
| `sdk.conxian.org` | 503 | Render suspended |
| `market.conxian.org` | 503 | Render suspended |
| `wallet.conxian.org` | 503 (429 header) | Render suspended |
| `www.conxian-labs.com` | 503 | Render suspended |
| `conxian-labs.com` | 301 → `www.conxian-labs.com` → 503 | Redirect into a dead origin |
| `control.conxian-labs.com` | 301 → `bos.conxian-labs.com` | **Fine** — intentional redirect |

The Cloudflare Worker `conxian-proxy` maps nine hostnames to origins. Seven of those nine
origins are suspended Render services:

```
conxian.org          -> conxian-org.onrender.com          SUSPENDED
www.conxian.org      -> conxian-org.onrender.com          SUSPENDED
nexus.conxian.org    -> conxian-nexus.onrender.com        SUSPENDED
docs.conxian.org     -> conxian-labs-site.onrender.com    SUSPENDED
sdk.conxian.org      -> conxian-labs-site.onrender.com    SUSPENDED
market.conxian.org   -> conxian-labs-site.onrender.com    SUSPENDED
wallet.conxian.org   -> conxian-labs-site.onrender.com    SUSPENDED
gateway.conxian.org  -> gateway-origin...:3000            ALIVE
api.conxian-labs.com -> gateway-origin...:3000            ALIVE
```

This is the single highest-leverage finding: **one Worker is the entire edge, and it points
seven hostnames at a platform that is switched off.**

### 2.2 Compute

Three DigitalOcean droplets, all active, all tagged `conxian`:

| Droplet | IP (redacted) | Serves |
|---|---|---|
| `conxian-gateway-node` | 46.101.x.x | Gateway v0.1.5 (current release) |
| `conxian-app` | 206.81.x.x | BOS |
| `conxian-lightning-node` | 206.189.x.x | bitcoind / lightningd / lnbits |

_Full droplet IP evidence is retained in restricted, need-to-know internal records._

The gateway droplet runs **v0.1.5**, which matches the newest tag — so although
`deploy.yml` has been failing since 2026-11-22, the live binary is current. It was almost
certainly placed there manually.

### 2.3 Data

Neon, org `Conxian Labs` (`org-silent-sun-00457600`):

| Project | PG | Region |
|---|---|---|
| Business Operating System | **19** | us-east-2 |
| Gateway | **19** | us-west-2 |
| Conxian Nexus | **19** | us-west-2 |
| conxius-platform | 18 | us-east-2 |
| conxian-core | 18 | us-east-2 |
| Software dev kit | 18 | us-east-2 |
| Business Operating System (old) | 18 | us-east-2 |
| market | 18 | eu-central-1 |

Four further pg18 projects sit in a second org (`org-green-star-30761625`, "Vercel:
Conxian-labs' projects") and appear unused by any service in this audit.

**Nexus has a provisioned pg19 database and no running service.** The data tier is ahead of
the compute tier.

### 2.4 Edge

| Component | State |
|---|---|
| Zones | `conxian-labs.com`, `conxian.org` — both active |
| Workers | `conxian-proxy`, `conxian-intake`, `conxian-fdc3-connector`, plus one content-signals generator |
| Tunnels | `conxian-bos-do`, `conxian-bos-tenant0` — **both healthy** |
| Pages | **None.** No Pages project exists, so no static-site fallback |

Because there are no Pages projects, every dead hostname has no alternative origin. The
public sites depend entirely on Render.

### 2.5 Pipelines — all failing

| Repo | Workflow | Last run | Result |
|---|---|---|---|
| `conxian-gateway` | `deploy.yml` | 2026-11-22 | **failure** |
| `conxian-gateway` | `release.yml` | 2026-08-01 | **failure** |
| `conxian-nexus` | `release.yml` | 2026-09-30 | **failure** |
| `conxian-business` | `publish-bos-image.yml` | 2026-11-13 | **failure** |
| `conxian-business` | `deploy-docs.yml` | 2026-06-17 | **failure** |
| `conxian-labs-site` | `deploy.yml` | 2026-11-22 | **failure** |
| `conxius-wallet` | `deploy-proxy.yml` | 2026-07-31 | **failure** |
| `conxius-wallet` | `android-release.yml` | 2026-07-31 | **failure** |
| `.github` | `deploy-docs.yml` | 2026-11-22 | **failure** |
| `conxius-platform` | `release.yml` | 2026-07-10 | **failure** |

The only green deployment-related workflow is
`conxian-business/render-deployment-conformance.yml` — an *auditor* of Render, not a
deployer. The organisation can check whether deployments conform; it cannot perform one.

**This is the systemic defect.** Individual missing services are symptoms. The cause is that
no repository in the organisation has a working path from commit to running service.

---

## 3. What needs to be deployed, in order

Ordered by whether it unblocks something else, not by effort.

### P0 — Restore the public surface (10 dead hostnames)

Nothing else matters to a visitor while `conxian.org` returns 503. The sites already exist
in `conxian-org-site` and `conxian-labs-site`; what is missing is a runtime.

- **Pick one target and commit to it.** The realistic options are a static Cloudflare Pages
  deployment (the sites are static, Pages is already inside the existing Cloudflare account,
  and it removes the dependency that just failed), or a container on a droplet behind the
  existing tunnels.
- **Then repoint `conxian-proxy`'s seven suspended origins** at the new target.
- **Blocker**: none technical. This is a decision plus roughly one deploy pipeline.

The Render suspension is a billing decision I cannot make and should not work around
silently. If Render is intended to come back, that is one conversation; if not, the Worker
map needs rewriting.

### P1 — Deploy Nexus

The only *architecturally required* service that is entirely absent.

- DB: provisioned (pg19, us-west-2).
- Code: `conxian-nexus` v0.4.23, Dockerfile present, tests exist.
- Missing: a published image or a droplet deployment, and a working `release.yml`.
- **Blocker**: `release.yml` has failed since 2026-09-30. Fix the pipeline first, or deploy
  the binary to a droplet the way the Gateway was deployed.

Deploying Nexus also makes `nexus.conxian.org` honest instead of a suspended origin.

### P1 — Deploy the admin dashboard

The control plane UI has never run anywhere. It is the surface that would let an operator
*see* the state this audit had to reconstruct by hand from six APIs.

- Dockerfile exists and builds; 445 tests pass.
- **Blocker**: it depends on the Gateway for metrics, and its live-source adapter returns
  503 when the Gateway is unreachable. Deploy it only where it can reach
  `gateway-origin.conxian-labs.com:3000`.

### P1 — Publish Gateway and Nexus OCI images

Required by #1555 item 1 and by any container-based client install.

- Neither image has ever been pushed to a registry. GHCR package listing requires
  `read:packages`, which the available token lacks, so I could not enumerate packages
  directly; the workflow evidence (build-only, no push step) is conclusive that Gateway
  publishes nothing.
- **Blocker**: needs a registry decision plus a signing story. Image signature verification
  is not implemented anywhere in the organisation.

### P2 — Publish `@conxian/cli`

Built, tested (26 tests), and unpublished. `@conxian/market-sdk` is published, so the
registry path is known to work.

- **Blocker**: a publish workflow and a decision on whether `2026.2.0` is the intended first
  public version.

### P2 — Replace the three protocol placeholders

`bisq-node`, `rgb-node`, `bitvm-node` are nginx stubs behind compose profiles. They are off
by default and block nothing. Deploy only when there is a real implementation to run.

### Do not deploy

- **`conxius-orbit`** — archived; GitHub returns 404 for it with the available token. Not a
  deployment target.
- **`conxian.github.io`** — archived. Superseded by `conxian-labs-site` / `conxian-org-site`.
- **The 4 pg18 projects in the Vercel org** — no service in this audit references them.
  Confirm before touching; deleting the wrong database is unrecoverable.

---

## 4. The dependency chain that actually matters

```
Render suspension  ──> 7 Worker origins dead ──> 10 hostnames 503
                                              └─> no public site at all

Failing release/deploy workflows ──> no new images or binaries can ship
                                  └─> Nexus cannot be deployed
                                  └─> @conxian/cli cannot be published
                                  └─> Gateway/Nexus images never published

No published images ──> client self-hosting (#1555) stays blocked
```

Fixing one Render billing decision restores 10 hostnames. Fixing the pipelines unblocks
Nexus, the CLI, and image publication. Those two actions cover almost everything.

---

## 5. Decisions needed from the owner

1. **Render**: restore billing, or migrate the two static sites to Cloudflare Pages and
   rewrite the Worker origin map? I recommend Pages — it removes a dependency that has
   already failed once, and the account is already there.
2. **Registry**: GHCR or another registry for Gateway/Nexus images, and is signing required
   before first publication?
3. **Nexus runtime**: droplet (matches Gateway's current pattern) or managed container
   platform?
4. **`@conxian/cli` version**: confirm `2026.2.0` as the first public version.

## 6. What I did not verify

- Droplet container inventories — no SSH key accepted on any of the three.
- GHCR package contents — token lacks `read:packages`.
- Whether the Neon pg18 projects hold live data — listing projects does not prove use.
- The four Vercel-org Neon projects' purpose.
- Whether Render suspension is purely billing or also policy.

Each of these is a place where I could be wrong, and each is cheap for an owner to confirm.

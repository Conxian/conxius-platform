# Billing Rail Enablement SOP (2026)

**Status: UNAVAILABLE, failing closed. Zero surfaces are sellable.** The inventory is
complete and enforced; no rail behind it is armed. Read section 3 before running any
command here.

Machine-readable source of truth: `platform/revenue-path.json`. Rail evidence:
`platform/crypto-rail.evidence.json`. Enforced by `scripts/verify_revenue_path.py`.

## 1. The rule

A surface is either **sellable** or **not sellable**, and the difference is evidence, not
intent. `platform/revenue-path.json` declares both, and the verifier refuses the claim when
they disagree:

- **`sellable: true`** — the surface's rail must not be `unavailable` in
  `platform/crypto-rail.evidence.json`. Declaring a price over an unarmed rail fails CI,
  because a buyer would reach a 503.
- **`sellable: false`** — must record a `reason` and a `requires`. "Not sellable" is a
  statement with a cause, not silence.

There is no third option. Adding a surface without a rail, or flipping one to sellable
without the evidence its rail demands, breaks the gate on purpose.

## 2. What counts as sellable

Derived from the inventory, never from this document:

```bash
python3 scripts/verify_revenue_path.py            # static, no network
python3 scripts/verify_revenue_path.py --live     # measures production
```

The static pass proves the inventory is internally consistent. The `--live` pass proves the
gateway actually quotes. Run `--live` **before announcing a price**, because it is the only
check that measures production rather than intent.

## 2a. Three layers, and why the surface never names a vendor

Staying provider-agnostic is structural, not a habit. Three files, three layers:

| Layer | File | Answers |
|---|---|---|
| **Surface** | `platform/revenue-path.json` → `surfaces[]` | what we sell |
| **Rail** | `platform/revenue-path.json` → `rails{}` | how money moves |
| **Provider** | `platform/payment-providers.json` | who executes it, and at what cost |

A surface names a **rail**, never a provider. `scripts/verify_revenue_path.py` fails
if a surface mentions a provider id at all:

```
revenue-path: surface 'eft-invoice' names provider(s) ['valr-onramp'];
              surfaces must name a rail, so providers stay swappable
```

That is what makes swapping LNbits for NWC, or PayFast for VALR, a registry edit
instead of a surface rewrite. Lock-in becomes a CI failure rather than a code
review opinion.

### The custody question is encoded, not remembered

Every provider declares an `activity`, and the doctrine status of that activity
decides what status it may hold:

| Activity | Doctrine | Requires | May be `available`? |
|---|---|---|---|
| `collection` | allowed | nothing | yes |
| `conversion` | requires-counsel | counselRequired | **no — must be `blocked-on-counsel`** |
| `custody` | prohibited | counselRequired | **no** |

So a provider cannot be quietly marked available if it converts or holds client
assets. Marking VALR's on-ramp as available fails immediately:

```
revenue-path: payment-providers: 'valr-onramp' performs 'conversion' and cannot be
              marked available before counsel; use blocked-on-counsel
```

This is deliberate. The question "who holds the funds during the sweep?" is the
one that decides whether a partner integration is commerce or an unlicensed
crypto asset service. Encoding it means it cannot be skipped by omission.

### `blockedBy` — every unsellable surface names its cause

`configuration` · `infrastructure` · `diligence` · `counsel` · `customer`

Current state, from the verifier:

```
7 surface(s), 0 sellable
blocked [configuration=1, counsel=2, customer=1, diligence=1, infrastructure=2]
```

The `customer=1` is `eft-invoice`, and it is the most important line in the file:
it is blocked on a buyer, not on engineering.

## 3. Prerequisite (no rail is armed)

Nothing can be sold today. Each rail needs one thing it does not have:

| Rail | Unit | Needs | State |
|---|---|---|---|
| `l402` | sat per call | `NWC_URI` from any NWC-capable wallet | **not armed** |
| `lightning-invoice` | sat per month | an invoice backend (`LIGHTNING_INVOICE_*`) | **not configured** |
| `fiat-card` | ZAR per month | third-party diligence to conclude | **deliberately dark** |

`platform/crypto-rail.evidence.json` records `disposition: unavailable` with three
observations, and `verify_crypto_rail.py` refuses any disposition its observations do not
support. The sell-side condition it states is exact:

> settlement is sellable only when a production preimage is verified

Do not work around this by marking a surface sellable. That is the defect this SOP exists to
prevent.

## 4. The two Lightning paths are not the same path

This is the trap that wastes days. The gateway has **two independent Lightning integrations**
and arming one does not arm the other.

### 4a. L402 per-call settlement — canonical, one variable

`internal/api/src/lib.rs` selects the settlement adapter from `NWC_URI` alone. With a valid
`nostr+walletconnect://` URI it uses the real NWC backend; otherwise it stays fail-closed.

```bash
NWC_URI='nostr+walletconnect://<wallet-pubkey>?relay=<wss-relay>&secret=<secret>'
```

- Uses `make_invoice` to issue and `lookup_invoice` to verify — server-issues, client-pays,
  server-verifies. It never pays a client-supplied invoice (the #874 fund-drain path).
- **No node, no bitcoind, no LNbits.** The wallet behind the URI already holds channels, so
  inbound liquidity is the wallet provider's problem, not yours.
- Priced at `L402_PER_CALL_SATOSHI = 1000` in `sBTC`, covering `/settle`,
  `/ingress/iso20022`, `/ingress/pain001`, `/ingress/papss`, `/ingress/brics`, `/erp/sync`.

**This is the fastest path to a first payment and it is one environment variable.**

### 4b. Subscription billing — separate, does not read `NWC_URI`

`internal/api/src/billing.rs` selects an invoice backend from `STRIKE_API_KEY` or the
`LIGHTNING_INVOICE_*` triplet. It does **not** consult `NWC_URI`. Arming L402 leaves
subscriptions unarmed.

```bash
LIGHTNING_INVOICE_CREATE_URL=<backend POST /api/v1/payments>
LIGHTNING_INVOICE_CHECK_URL=<backend GET  /api/v1/payments/{payment_hash}>
LIGHTNING_INVOICE_API_KEY=<invoice key, sent as X-Api-Key>
```

`STRIKE_API_KEY` is accepted by the code but is custodial. Prefer the invoice backend.

## 5. Pricing must be sats-native

The two plans that carry the revenue model — `indie` and `business` — are the only two with a
USD target, and the pricing resolver fails closed without a BTC/USD rate:

| Plan | `amount_sats` | `usd_cents` | Without sats pricing |
|---|---:|---:|---|
| `starter` | 0 | none | 200 |
| `indie` | 37,700 | $29 | **503** |
| `business` | 128,000 | $99 | **503** |
| `enterprise` | 1,000,000 | none | 200 |

Preferred, once a build carrying it is deployed:

```bash
BILLING_PRICING_MODE=sats      # prices at amount_sats; never consults a BTC/USD rate
```

Immediate, on a build that predates `BILLING_PRICING_MODE`:

```bash
BILLING_BTC_USD_REFERENCE=<usd per btc>   # fiat-anchored; the 503 disappears today
```

## 6. Procedure

Copy-paste, not judgement:

```bash
./scripts/enable_revenue_path.sh --nwc-uri 'nostr+walletconnect://...'
```

The script backs up the env file, upserts the keys, restarts the gateway, and verifies. It
exits non-zero when verification fails, so it is safe to run unattended.

Then confirm against production:

```bash
python3 scripts/verify_revenue_path.py --live
```

## 7. Boot secrets

The gateway refuses to start without all three, and names each missing one:

```bash
API_TOKEN=... OFFLINE_QUEUE_SECRET=... SETTLEMENT_INGRESS_SECRET=...
```

These are `secret` class and belong in the vault, not in a shell profile. While the vault is
inoperable (`docs/operations/VAULT_READ_SOP_2026.md`), their honest status is **unavailable** —
do not paste values into a committed file to get past this.

## 8. Verification

| Check | Command | Meaning |
|---|---|---|
| Inventory consistent | `python3 scripts/verify_revenue_path.py` | No surface claims a price without a rail |
| Production quotes | `python3 scripts/verify_revenue_path.py --live` | Paid plans return 200 |
| Rail disposition | `python3 scripts/verify_crypto_rail.py` | Disposition matches its evidence |
| Vault key coverage | `python3 scripts/verify_vault_read_sop.py` | Every required key classified |

## 9. Known gap

The subscription rail has no NWC support. A deployment armed only with `NWC_URI` can take
L402 payments but cannot sell a subscription, because `billing.rs` does not read that
variable. Closing it means teaching `InvoiceBackendSelector` to reuse
`nwc_backend::NwcLightningBackend` — one backend variant, no new infrastructure. Until then,
do not describe subscriptions as purchasable on an NWC-only deployment.

# Vault Asset Audit — 2026-11-30

**Scope**: "The Vault" — the `Conxian/conxius-wallet` product — plus the two other things
called a vault in this organisation: the OP_VAULT (BIP-345) code in this repository, and the
secrets store.

**Evidence boundary**: measured 2026-11-30 from this control-plane repository via GitHub,
Cloudflare, DigitalOcean and Neon APIs plus live HTTP probes. Repository secrets cannot be
enumerated with the available token (`403`), so release-signing and Play credentials are
**unverified**, not confirmed absent.

---

## 1. What the Vault is

`conxius-wallet` describes itself as a *non-custodial, sovereign-first wallet for the Bitcoin
ecosystem*, with Bitcoin L1 as the canonical trust and finality root. It is TypeScript, ~6 MB,
built with Vite and Capacitor, producing a web bundle and an Android app
(`com.conxius.wallet`).

| Property | Value |
|---|---|
| Default branch | `main` |
| Last push | 2026-11-30 |
| CI on `main` | **success** (2026-11-30 00:17) |
| Latest tags | `v1.9.5`, `v1.9.2` |
| Open issues | 4 (#929, #888, #727, #357) |
| Dockerfile | **None** — it is a PWA plus an Android app, not a server |

The wallet builds and its tests pass. That is not the problem. **The problem is that it has
never been delivered to a user through any channel.**

## 2. Distribution: three channels, all closed

### 2.1 Google Play — never published

`android-release.yml` is 677 lines and is the most rigorous pipeline in the organisation:
pinned immutable action SHAs, a dependency-audit gate with approved exceptions, signed APK
and AAB build, CycloneDX SBOM, build-provenance attestation, publication to the Play
production track, plus explicit retry and recover-only paths that refuse to rebuild.

It has **run exactly once**, manually dispatched on **2026-07-31**, and **failed at job level**
before any step recorded a conclusion. The available token cannot read job logs or list
repository secrets, so I cannot state the cause. What I can state:

- No release exists with assets. `v1.9.5` (2026-10-08) and `v1.9.2` (2026-05-30) both show
  **zero assets** — no APK, no AAB, no SBOM published anywhere.
- The workflow requires release keystore material and Play credentials
  (`Validate release signing preconditions`, `Decode Android release keystore`), which is
  where an unconfigured repository fails first.

So the most probable cause is missing signing secrets, but that is an inference, not a
measurement.

### 2.2 Web — misrouted, not merely suspended

`wallet.conxian.org` returns 503. The cause is worse than the Render suspension:

```
conxian-proxy Worker origin map:
  wallet.conxian.org -> conxian-labs-site.onrender.com
```

`conxian-labs-site` is the **marketing site**. Even with Render fully restored, that hostname
would serve marketing content, not the wallet. This is an independent routing defect that the
suspension has been masking.

The wallet does produce a hostable web bundle — CI runs a `Web build` step and the project has
`index.html` and `vite.config.ts`. Nothing needs building to fix this; something needs to be
pointed at the right origin.

### 2.3 Fiat on-ramp — absent

The wallet's `docs/architecture/GCP_INFRASTRUCTURE.md` specifies a **Changelly Proxy** on
Google Cloud Run in project `gen-lang-client-0264096458`, existing to keep
`CHANGELLY_API_SECRET` off the device. It is deployed by `deploy-proxy.yml`, which has been
**failing since 2026-07-31**.

The wallet's fiat path therefore has no backend. The wallet fails closed, which is correct
behaviour, but the capability is unavailable.

### 2.4 Bisq — expected, but a stub

The same infrastructure doc places a **Bisq Node** on Compute Engine as a stateful dependency.
In this repository, `bisq-node` in `docker-compose.yml` is `nginx:1.27-alpine` behind the
`bisq` profile. The wallet's Bisq path has no real node to talk to.

## 3. The other vault: OP_VAULT (BIP-345)

`docs/GAPS.md` records **G-54** as *"🟢 Active Scaffolding & Unit Verified. BIP-345 covenant
state machine, timelock maturity, emergency recovery, and capacity bounds"* in
`services/admin-dashboard/src/lib/support/opVault.ts`.

Having read all 183 lines, that description overstates what exists.

**What it actually is**: an in-memory state machine over a `Map`, with four states
(`locked`, `unvaulting`, `recovered`, `withdrawn`), a block-height delay check, a 1,000-vault
capacity cap, and argument validation. The tests pass and the validation is sound.

**What it is not**: Bitcoin code.

| Expectation from "BIP-345 covenant state machine" | Present? |
|---|---|
| Build an OP_VAULT scriptPubKey | **No** |
| Construct a witnessScript / taproot tree | **No** |
| Create or sign a PSBT | **No** |
| Talk to bitcoind | **No** |
| Persist state anywhere | **No** — process memory only |
| Be reachable from any route or page | **No** — only the test imports it |

`recoveryScriptPubKey` and `targetScriptPubKey` are declared in `VaultConfig` and **never
read**. The strings `OP_VAULT`, `OP_UNVAULT` and `OP_VAULT_RECOVER` appear **only in comments**.
`triggerRecovery` sets a state and stores a caller-supplied transaction ID; it does not verify,
build, or broadcast anything.

The word "scaffolding" in the gap entry is defensible. The rest of the sentence is not: this
models the *state transitions* of a vault, and it cannot vault a single satoshi. A reader
scanning the gap register would reasonably conclude a covenant implementation exists.

**Recommendation**: restate G-54 as a state-machine model with no chain interaction and no
consumers, and keep it out of any deployment plan until a script-construction layer exists.
This audit applies that restatement to `docs/GAPS.md`.

### 3.1 Adjacent claim with the same defect: G-53

Checking the neighbouring entry found the same pattern. **G-53** claimed
*"🟢 Implemented & Unit Verified. HTLC hold invoices"* in
`services/admin-dashboard/src/lib/support/asyncPayments.ts`.

That file is closer to real than `opVault.ts` — it genuinely computes
`SHA256(preimage)` as a payment hash, which is correct HTLC arithmetic, and enforces expiry
and capacity. But it emits **no BOLT11 invoice** (no `lnbc` prefix, no bech32 encoding), so
no wallet could pay against it; it performs no node interaction, persists nothing, and is
imported only by its own test.

Corrected to "Payment-Hash Model — Not a Lightning Implementation" in the same change.

**The pattern is the finding.** Two consecutive gap entries marked green or "implemented"
describe in-memory models of a protocol with no chain interaction and no consumers. That is
worth an audit of the whole gap register against the same test — *does this code touch the
network it claims to, and does anything call it?* — rather than fixing these two in isolation.

## 4. Capability honesty: the wallet is better than the platform here

`conxius-wallet/docs/operations/CAPABILITY_TRUTH.md` is the most honest document I found
anywhere in the organisation:

> SDK PR #560 records 42 registry identifiers, 52 built-in assets (29 active), 43 protocol
> modules, 70 capability-evidence rows, and 19 exact Core projections. Those inventories do
> not prove 70 connected networks or production signing. […] Native selection, an implemented
> crypto primitive, a StrongBox name, or a final signature alone cannot qualify provider
> custody, threshold enforcement, broadcast/finality, or recovery. Do not replace fail-closed
> results with registry fallback.

That is the standard the rest of the organisation should be held to. Note the inversion:
**the wallet's own documentation is more conservative than this platform's gap register.**

## 5. A stale claim to correct

Platform `AGENTS.md` states:

> `conxius-wallet` — native L1 sign+broadcast done; BDK sync-only + 12 non-L1 managers
> fail-closed (**#1283**)

**Issue #1283 does not exist** in `conxius-wallet` (API returns 404). The claim cannot be
traced to its source, and the wallet's open issues are #929, #888, #727, #357 — none of which
is a capability-manifest tracking issue. Either the number refers to a different repository,
or it was never filed. This should be corrected rather than carried forward.

## 6. What needs to be deployed

Ordered by what can actually be delivered.

### P0 — Choose a wallet distribution channel and ship one

The wallet is built, tested, and green, with no delivery path. Of the three channels, only
the web path is achievable without credentials I cannot verify:

- **Web (recommended first)**: the CI already produces a web bundle. Host it on Cloudflare
  Pages and repoint `wallet.conxian.org` at it — which also fixes the misrouting in §2.2.
- **Play**: unblocked only by configuring release signing and Play credentials, then
  dispatching `android-release.yml`. The pipeline itself looks sound and does not need
  rewriting.

### P1 — Changelly proxy, or accept no fiat on-ramp

Fix `deploy-proxy.yml` (GCP Cloud Run) if the fiat path is in scope. If it is not, say so and
stop advertising an on-ramp.

### P2 — Bisq node

Only worth deploying if the wallet's Bisq path is intended to work. It is an nginx stub today.

### Do not deploy

- **OP_VAULT (G-54)** — no chain interaction, no consumers. Nothing to deploy.
- **`conxius-orbit`** — archived, 404.

## 7. Decisions needed

1. **Wallet distribution**: web-first via Pages, Play-first via signing credentials, or both?
2. **Fiat on-ramp**: is Changelly in scope, and are the GCP credentials current?
3. **G-54 wording**: approve restating it as a model rather than a covenant implementation?
4. **#1283**: does the referenced issue exist elsewhere, or should the AGENTS.md claim be
   removed?

## 8. What I did not verify

- Android release failure cause — job logs and repository secrets are not readable with this
  token. The keystore inference in §2.1 is a hypothesis.
- Whether a Play Store listing for `com.conxius.wallet` exists — outside GitHub and Cloudflare.
- Whether the GCP project `gen-lang-client-0264096458` still exists or still has the Changelly
  keys.
- The wallet's runtime behaviour on a device — no APK exists to install.

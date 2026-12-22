# Live system verification — 2026-12-22

> **Method:** every claim below was measured against a live source this session (HTTP probe,
> GitHub API, Cloudflare API, vault decryption, or a local gate run). Claims taken from
> documentation or from an external audit were re-tested rather than repeated.
> **Scope:** platform preflight, lifecycle gates, knowledge store, vault, tenant0 access,
> organisation repositories, cloud credentials, releases.
> **Excluded by design:** `docs/audits/*` history, `CHANGELOG.md`.

## Verdict summary

| Area | Result |
|:---|:---|
| Lifecycle control gates | 23/24 pass; `verify_provider_capabilities` failed for a missing dependency, now declared |
| Admin dashboard tests | 471 pass across 51 files; `tsc --noEmit` clean; `next build` compiles |
| Root TypeScript suites | 70 pass (agent discovery 22, coordination 27, revenue observation 21) |
| `packages/cli` | 29 pass |
| Documentation | `verify_documentation.py` pass, 311 active Markdown files |
| Repository references (live) | pass, 16 organisation repositories |
| Branch protection | **fail, 3 violations** |
| Product preflight | **2 of 8 assets live, score 25, `passed=false`** |
| Tenant0 access | Zero Trust enforced on web and SSH; no identity provider configured |
| Vault | Tenant0 envelope vault opens; platform sops vault has no key material |

## Corrections to previously recorded claims

### Repositories that do not exist

Three repositories referenced in current-facing documents and in an external audit return
HTTP 404 and must not be treated as stack layers:

| Repository | Recorded role | Live status |
|:---|:---|:---|
| `Conxian/Conxian` | Protocol layer, Clarity contracts | 404, absent |
| `Conxian/conxian_ui` | Access and client layer | 404, absent |
| `Conxian/conxius-orbit` | Deployment CLI | 404, deleted |

The organisation has 16 live repositories: 13 public, 3 private.

### Versions

| Item | Previously recorded | Measured |
|:---|:---|:---|
| `lib-conxian-core` | v0.3.3 | **v0.4.0**, released 2026-12-17 |
| `conxian-nexus` | v0.4.23 | **release v0.4.23**, but the deployed service reports **0.5.0** |
| `conxius-enclave-sdk` | v2.0.x, production, TEE attestation | **v2.2.0**, self-described as stable but conditional; value-bearing signing is not enabled |
| `conxian-gateway` | v0.1.5 | v0.2.0 |

### The Nexus release-traceability gap

`nexus.conxian.org/health` reports `version: "0.5.0"`. The newest GitHub release is `v0.4.23`
from 2026-09-30. **The deployed artifact cannot be traced to a signed release.** For a product
whose managed tier is sold on capability attestation, this is the first thing an independent
reviewer would open with. Either tag what is deployed or roll production back to the tagged
release; the current state is not defensible either way.

### Capability claims

| Claim | Verdict | Evidence |
|:---|:---|:---|
| ALEX settlement has no signer, broadcast, receipt or reconciliation path | **True** | `internal/engine/src/stacks/alex.rs` returns an explicit disabled error |
| Stacks state logic runs on a simulated RPC in production | **False** | `cmd/gateway/src/main.rs` constructs `StacksRpcClient`; the simulated type exists only inside a test module |
| pacs.008 and pacs.009 are unimplemented despite the route existing | **False** | `ingress_iso20022` performs TEE attestation verification, ISO normalisation and sanctions screening before proposing settlement |
| Fiat on-ramp includes Investec | **False** | `INVESTEC_MODE` was removed; providers are Ramp, Stitch, Ozow, Papss, AlchemyPay, Banxa |
| `conxian_market` collects a protocol fee | **False** | Its own research notes record the fee as blocked with `protocolFeeActive: false`; escrow is local bookkeeping |

## Gates that are red and invisible

GitHub Actions is organisation-wide billing-locked until 2027-01-05. Every run dies in about
six seconds with **zero steps**, which is an account-level block, not a code failure. Because
of that, a gate that is genuinely failing has not been visible.

`verify_branch_protection.py` exits 1 with three violations:

1. Ruleset `main-required-checks` carries required status checks **and** a `RepositoryRole:pull_request` bypass actor, which skips them.
2. Ruleset `main-required-extras` has the same shape.
3. None of the nine mandatory contexts is enforced by a bypass-free ruleset on `refs/heads/main`.

This gate is wired into `.github/workflows/branch-protection-verify.yml`, so it will fail on the
first run after the billing unblock. Fix the rulesets before 2027-01-05, or the unblock will
look like it did not work.

## Product preflight

`runPreFlightDiagnostics` against live endpoints:

```
database     misconfigured      gateway      healthy   1056ms
cache        misconfigured      nexus        healthy   1799ms
bitcoin-rpc  misconfigured      m2m-token    unauthorized
stacks-rpc   misconfigured      enclave      misconfigured
overallScore=25  passed=false
```

Six of eight assets are unconfigured. Two causes, both structural rather than accidental:

- The working vault lives in `Conxian/conxian-tenant0-access`, not here. The platform reads
  none of it. See `platform/vault-keys.json`.
- `platform/vault-keys.json` records a sops vault whose `.sops.yaml` still has its age and PGP
  recipients commented out, so `sops -d` fails closed and none of the 24 required keys has a
  read path. That is honest, and it is the blocker.

## Tenant0 access

Zero Trust is enabled and enforced on both surfaces:

| Application | Status |
|:---|:---|
| `tenant0.conxian-labs.com` | 302 to the Access login, 24h session |
| `ssh-tenant0.conxian-labs.com` | 302 to the Access login, 24h session |
| `bos.conxian-labs.com/api/health` | `bypass` for `everyone`, deliberate liveness probe |

`ACCESS.md` in the tenant0 repository still describes the ungated web origin as the
highest-value open gap. That gap is **closed**; the document is stale in the safe direction.

Two open items there:

- **No identity provider is configured.** Human login is an email one-time PIN to a single
  address. The recorded identity decision is Zoho Directory with SAML and SCIM, so tenant0
  login does not yet share an offboarding path with the rest of the estate.
- **Service-token sprawl.** Four tokens hold non-identity access to tenant0 web and SSH. Two
  were last seen in early December and carry policy grants with no active consumer.

## Vault

Two vaults exist and only one works.

| Vault | Backend | State |
|:---|:---|:---|
| `conxius-platform` `platform/vault-keys.json` | sops | 24 required keys, **no read path**, no recipients configured |
| `conxian-tenant0-access` | AES-256-GCM under HKDF from the passphrase | **27 secrets sealed**, opens with the vault passphrase |

The tenant0 vault was opened and verified this session. One defect has no guard:

**Neither sealed private key matches the public key committed beside it.**

| Artifact | OpenSSH fingerprint |
|:---|:---|
| Sealed `id_ed25519.enc.json` | `SHA256:xpAvVfzYHzP0Qi8AoR+NmJzZPztniThYrv7rBeCVZyg` |
| Committed `id_ed25519.pub.txt` | `SHA256:qk4iFALgDgc1ixcqxS+6e/6n3yRamhklGd0FeGL/BqM` |
| Sealed `secrets/do-operator-id_ed25519.enc.json` | `SHA256:fbVpDGLaJmbG3RHnXjtH9gWOaqUfFtV1RxzsSO46U2I` |
| Committed `do-operator-id_ed25519.pub.txt` | `SHA256:cUYSM5uEjBNJ/xGLDWegBQu0sKqqx55vyWo7P7QoJxE` |

The last row matches the fingerprint recorded in that repository's `DO_DROPLETS.md` exactly, so
the committed DigitalOcean operator key is the one registered with the provider. The vault seals
a different private key for the same purpose. The tenant0 pair has the same shape.

Fingerprints were confirmed two ways: by hashing the committed key blob, and by deriving the
public key from the sealed private key's Ed25519 seed. Both agree, so this is not a parsing
artefact.

`box-setup.sh` installs the public key file; `connect.sh` decrypts the private key. Those are two
different keypairs, on both keys. Either the documented login is broken, or unrecorded keys are
authorised on the box and on the droplets. No conformance check compares them, which is why it
drifted.

## Fabricated governance identities

`services/admin-dashboard/src/lib/sidl/defaults.ts` seeded four operators, four frontends and a
cart mandate, all asserting recognition by proposals that do not exist. Three of the four
seeded frontend hostnames have **no DNS record at all**, and the fourth resolves to a
Cloudflare discard-prefix placeholder with no origin.

All four exports are now empty, matching the reasoning already applied to
`DEFAULT_SIDL_PROPOSALS`. The sBTC frame cart survives as a demo fixture behind
`CONXIAN_SIDL_DEMO_CART=1` with a computed timestamp, and its frame button renders only when
the fixture is enabled.

## Cloud credentials

| Credential | Result |
|:---|:---|
| `AWS_ACCESS_KEY` / `AWS_SECRET_KEY` | `InvalidClientTokenId` — invalid or deleted, consistent with the retired signer key |
| `DIGITAL_OCEAN_API_KEY` | 401 — valid token format, revoked or expired |
| `CLOUDFLARE_API_TOKEN` | Works, both zones active |
| `NEON_API_KEY` | Works, 4 projects, PostgreSQL 18 |
| `RENDER_API_KEY` | Works, 0 services, confirming the Render migration is complete |

The AWS footprint is the security and identity baseline from 2026-12-09: CloudTrail, GuardDuty,
three KMS release keys with a two-of-three signing quorum, IAM Identity Center, and a $50
monthly budget, at roughly $7–10 per month. **No compute is deployed there.** The recorded
decision is to keep the $1,000 credit as an AWS-only security and identity budget and to add no
AWS service that duplicates DigitalOcean or Neon until revenue exists.

## Work completed in this session

- Declared `cryptography>=42` in `requirements.txt`. Four workflows installed it ad hoc, so a
  clean clone could not run its own capability gate.
- Emptied the fabricated operator, frontend and cart-mandate seeds; gated the demo cart behind
  `CONXIAN_SIDL_DEMO_CART`; computed its timestamp; exported `FrameButton` so the frame route
  can type its buttons.
- Added `sidlDefaults.test.ts` so a fabricated identity cannot return silently.
- Recorded the sibling vault in `platform/vault-keys.json` so `vault.operable: false` is not
  read as "no Conxian secret can be read".

## Open items, in order

1. Apply the branch-protection ruleset fix before 2027-01-05.
2. Add a key-fingerprint assertion to the tenant0 conformance suite, then reconcile the sealed
   key against the committed public key.
3. Seal `nexus-admin-api-token`, recorded as a P0 gap in the tenant0 vault coverage matrix.
4. Revoke the two Access service tokens with no active consumer.
5. Configure the Zoho Directory identity provider so tenant0 login shares the estate's
   offboarding path.
6. Tag the deployed Nexus build, or roll production back to `v0.4.23`.
7. Give the platform a read path to its 24 required keys, or state plainly that it has none.
8. Prove one settlement end to end. The ALEX broadcast and reconciliation path is the code
   blocker; nothing above substitutes for it.

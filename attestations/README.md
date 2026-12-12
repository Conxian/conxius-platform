# Attestations

Signed, machine-readable evidence for Conxian verification work.

| File | Schema | Subject |
|---|---|---|
| `bitvm/2026-12-12.json` | `conxian.test-attestation.v1` | BitVM2 bridge suite: 34/34 pass, typecheck pass, coverage 89.45/82.26/100/89.92 |
| `bitvm3/2026-12-12.json` | `conxian.paper-alignment-attestation.v1` | BitVM3 vs IACR 2026/933: no GC backend; all surfaces fail closed |

## Verify

Verification requires the pinned trust root. An attestation signed by any key
not listed in `attestations/trust/keys.json`, or by a revoked or expired key, is
rejected.

```bash
# BitVM2: signature, subject file hashes, and trust root
python3 scripts/sign_test_attestation.py verify \
  --attestation attestations/bitvm/2026-12-12.json \
  --subject-root . \
  --trust-root attestations/trust/keys.json

# BitVM3: signature and trust root (multi-repo subjects; hashes are embedded)
python3 scripts/sign_test_attestation.py verify \
  --attestation attestations/bitvm3/2026-12-12.json \
  --trust-root attestations/trust/keys.json
```

The `Verify attestations` workflow runs these commands and the verifier tests on
every change under `attestations/`.

## Trust root

`attestations/trust/keys.json` pins each authorized `keyId`, its public key, the
schemas it may sign, its status, and an expiry. Rotate or revoke keys by editing
that file; never edit an existing attestation to match a new key.

## Sigstore keyless bundles (optional)

For a public, identity-based anchor, run the `Sign attestations (keyless)`
workflow (`workflow_dispatch`) or push an `attestations-*` tag. It signs both
JSON files with Sigstore keyless (Fulcio + Rekor) and uploads `sigstore-bundles`.

```bash
cosign verify-blob \
  --bundle bitvm-2026-12-12.sigstore.json \
  --certificate-identity-regexp '^https://github.com/Conxian/conxius-platform/.github/workflows/attestations-sign.yml@refs/(heads/(dev|staged|main)|tags/attestations-.+)$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  attestations/bitvm/2026-12-12.json
```

The bundle proves which workflow identity signed the blob and records the
signature in the Rekor transparency log. Bundles are workflow artifacts; attach
them to a release for durable retention. See the
[Sigstore documentation](https://docs.sigstore.dev/).

## Keys

| keyId | publicKeyHex |
|---|---|
| `openhands-bitvm-attest-2026-12-12` | `d6484b27e041f362b2ee1c355c1bfb56ecde7a758619cb2da41cbdb7f832d8e9` |
| `openhands-bitvm3-alignment-2026-12-12` | `4086dca31c841796824dcfec9f5f405d99c536a8d9702feb7a3222b8859b440d` |

The current keys are **ephemeral**: generated per run, private keys not persisted,
and pinned only for the 2026-12-12 attestations. The trust root is the
authorization anchor; it is not a long-lived identity. Future attestations should
use a vault-backed key and add its public key to the trust root before signing.

## Scope

- BitVM2: the suite and module under `services/admin-dashboard`.
- BitVM3: no garbled-circuit backend, fraud witness, or variable-difficulty light
  client is implemented. The attestation records that boundary; it does not claim
  BitVM3 soundness or completeness.

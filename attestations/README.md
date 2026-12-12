# Attestations

Signed, machine-readable evidence for Conxian verification work.

| File | Schema | Subject |
|---|---|---|
| `bitvm/2026-12-12.json` | `conxian.test-attestation.v1` | BitVM2 bridge suite: 34/34 pass, typecheck pass, coverage 89.45/82.26/100/89.92 |
| `bitvm3/2026-12-12.json` | `conxian.paper-alignment-attestation.v1` | BitVM3 vs IACR 2026/933: no GC backend; all surfaces fail closed |

## Verify

```bash
# BitVM2: signature + subject file hashes
python3 scripts/sign_test_attestation.py verify \
  --attestation attestations/bitvm/2026-12-12.json --subject-root .

# BitVM3: signature (multi-repo subjects; file hashes are embedded)
python3 scripts/sign_test_attestation.py verify \
  --attestation attestations/bitvm3/2026-12-12.json
```

## Keys

| keyId | publicKeyHex |
|---|---|
| `openhands-bitvm-attest-2026-12-12` | `d6484b27e041f362b2ee1c355c1bfb56ecde7a758619cb2da41cbdb7f832d8e9` |
| `openhands-bitvm3-alignment-2026-12-12` | `4086dca31c841796824dcfec9f5f405d99c536a8d9702feb7a3222b8859b440d` |

The private keys were generated for each run and were not persisted. The signature
proves the payload was not altered after signing; it is not anchored to a long-lived
Conxian trust root. To anchor, re-sign with the vault signer and publish the public
key in the platform trust roots.

## Scope

- BitVM2: the suite and module under `services/admin-dashboard`.
- BitVM3: no garbled-circuit backend, fraud witness, or variable-difficulty light
  client is implemented. The attestation records that boundary; it does not claim
  BitVM3 soundness or completeness.

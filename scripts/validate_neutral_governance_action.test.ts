import test from 'node:test'
import assert from 'node:assert/strict'
import Ajv2020 from 'ajv/dist/2020.js'
import addFormats from 'ajv-formats'
import schema from '../platform/neutral-governance-action.schema.json' with { type: 'json' }
import { evaluateGovernanceAction, canonicalGovernancePayload, verifyGovernanceSignature, type GovernanceAction, type Keyring } from './neutral-governance-action'

const ajv = new Ajv2020({ allErrors: true, strict: true })
addFormats(ajv)
const validate = ajv.compile(schema)

const NOW = new Date('2026-11-30T12:00:00Z')
const DIGEST = `sha256:${'a'.repeat(64)}`

const bindingAction: GovernanceAction = {
  schemaVersion: 'governance-action/v1',
  actionId: 'action:2026:00000001',
  domain: 'conxian-governance',
  actor: { id: 'actor:steward-1', keyId: 'key:steward-1' },
  provider: { id: 'clarity-executor', capabilityId: 'governance.vote-cast' },
  proposalDigest: DIGEST,
  selection: { kind: 'single-choice', options: ['yes'] },
  weightSource: 'claims-cu',
  nonce: '1',
  expiresAt: '2026-12-01T12:00:00Z',
  idempotencyKey: 'idempotency:2026:00000001',
  binding: true,
  anchor: { family: 'bitcoin-l1', height: 180000 },
  signature: { algorithm: 'secp256k1', keyId: 'key:steward-1', value: 'ipeuSPkTb3STRIV+YY+Rlg/NVWetl+wgQ3peHcF+wog0RD+u838/Z3iAhCqt5mHWGxqjtsD/kiQ1/OBwTLGRhA==' }
}

const signalAction: GovernanceAction = {
  ...bindingAction,
  actionId: 'action:2026:00000002',
  idempotencyKey: 'idempotency:2026:00000002',
  binding: false,
  anchor: undefined,
  signature: undefined
}

const SECP256K1_PUBLIC_KEY = 'MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAEEdJ3yi2VYTxwr77G2Y0XQvbzD6xH++u6TcF8tWwkn+jjRV0IvYS0l5FsCdIO+bT0KVMdXolUJ3xgTS99HmBCUw=='
const ED25519_PUBLIC_KEY = 'MCowBQYDK2VwAyEARNl2VJLBnx1JQiLCfXuBjT1fp9//uMQauYSY04LXUNk='
const ED25519_SIGNATURE = 'hShJdrp5KdrNSLeH+JKcqq7zL51Tehadeq137ZVntlU9rYd6nNgdJuKdJ5YNvV2K61lkGL076CkK5okwrsyVAg=='

const KEYRING: Keyring = {
  'key:steward-1': { algorithm: 'secp256k1', publicKey: SECP256K1_PUBLIC_KEY }
}

const ED25519_KEYRING: Keyring = {
  'key:steward-1': { algorithm: 'ed25519', publicKey: ED25519_PUBLIC_KEY }
}

const CANONICAL_PAYLOAD = 'conxian.governance-action.v1\n{"actionId":"action:2026:00000001","actor":{"id":"actor:steward-1","keyId":"key:steward-1"},"anchor":{"family":"bitcoin-l1","height":180000},"binding":true,"domain":"conxian-governance","expiresAt":"2026-12-01T12:00:00Z","idempotencyKey":"idempotency:2026:00000001","nonce":"1","proposalDigest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","provider":{"capabilityId":"governance.vote-cast","id":"clarity-executor"},"schemaVersion":"governance-action/v1","selection":{"kind":"single-choice","options":["yes"]},"weightSource":"claims-cu"}'

test('accepts a binding action with anchor and signature', () => {
  assert.equal(validate(bindingAction), true)
  const outcome = evaluateGovernanceAction({ action: bindingAction, now: NOW, keyring: KEYRING })
  assert.equal(outcome.state, 'accepted')
  assert.equal(outcome.state === 'accepted' && outcome.binding, true)
  assert.equal(outcome.state === 'accepted' && outcome.anchoredAt?.height, 180000)
})

test('accepts a non-binding signal action without an anchor', () => {
  assert.equal(validate(signalAction), true)
  const outcome = evaluateGovernanceAction({ action: signalAction, now: NOW })
  assert.equal(outcome.state, 'accepted')
  assert.equal(outcome.state === 'accepted' && outcome.binding, false)
  assert.equal(outcome.state === 'accepted' && outcome.anchoredAt, null)
})

test('rejects a binding action without an anchor', () => {
  const { anchor: _anchor, ...unanchored } = bindingAction
  assert.equal(validate(unanchored), false)
  assert.deepEqual(
    evaluateGovernanceAction({ action: unanchored as GovernanceAction, now: NOW }),
    { state: 'rejected', reason: 'a binding action requires an anchor' }
  )
})

test('rejects a binding action without a signature', () => {
  const { signature: _signature, ...unsigned } = bindingAction
  assert.equal(validate(unsigned), false)
  assert.deepEqual(
    evaluateGovernanceAction({ action: unsigned as GovernanceAction, now: NOW }),
    { state: 'rejected', reason: 'a binding action requires a signature' }
  )
})

test('rejects a malformed proposal digest', () => {
  assert.equal(validate({ ...bindingAction, proposalDigest: 'sha256:short' }), false)
  assert.equal(validate({ ...bindingAction, proposalDigest: `md5:${'a'.repeat(64)}` }), false)
})

test('rejects a zero or absent anchor height', () => {
  assert.equal(validate({ ...bindingAction, anchor: { family: 'bitcoin-l1', height: 0 } }), false)
  assert.equal(validate({ ...bindingAction, anchor: { family: 'bitcoin-l1' } }), false)
})

test('rejects an unrecognized anchor family', () => {
  const action = { ...bindingAction, anchor: { family: 'ethereum', height: 180000 } }
  assert.equal(validate(action), true)
  assert.deepEqual(
    evaluateGovernanceAction({ action, now: NOW, keyring: KEYRING }),
    { state: 'rejected', reason: 'anchor family ethereum is not recognized' }
  )
})

test('accepts a routine action anchored to stacks-burn', () => {
  const routine = { ...signalAction, anchor: { family: 'stacks-burn', height: 180000 } }
  assert.equal(validate(routine), true)
  const outcome = evaluateGovernanceAction({ action: routine, now: NOW })
  assert.equal(outcome.state, 'accepted')
  assert.equal(outcome.state === 'accepted' && outcome.anchoredAt?.family, 'stacks-burn')
})


test('rejects an action without a stated weight source', () => {
  const { weightSource: _weightSource, ...unweighted } = bindingAction
  assert.equal(validate(unweighted), false)
  assert.deepEqual(
    evaluateGovernanceAction({ action: { ...bindingAction, weightSource: '  ' }, now: NOW }),
    { state: 'rejected', reason: 'weightSource is required; the platform holds no default' }
  )
})

test('rejects weighted selection without weights, and misaligned weights', () => {
  assert.equal(validate({ ...bindingAction, selection: { kind: 'weighted', options: ['yes', 'no'] } }), false)
  assert.equal(
    validate({ ...bindingAction, selection: { kind: 'weighted', options: ['yes', 'no'], weights: [1] } }),
    true
  )
  assert.deepEqual(
    evaluateGovernanceAction({
      action: { ...bindingAction, selection: { kind: 'weighted', options: ['yes', 'no'], weights: [1] } },
      now: NOW
    }),
    { state: 'rejected', reason: 'weights must align with options' }
  )
})

test('rejects an expired action', () => {
  assert.deepEqual(
    evaluateGovernanceAction({ action: bindingAction, now: new Date('2026-12-02T12:00:00Z') }),
    { state: 'rejected', reason: 'action expired' }
  )
})

test('rejects an unparseable expiry', () => {
  assert.deepEqual(
    evaluateGovernanceAction({ action: { ...bindingAction, expiresAt: 'soon' }, now: NOW }),
    { state: 'rejected', reason: 'expiresAt is not a valid timestamp' }
  )
})

test('rejects a replayed nonce', () => {
  assert.deepEqual(
    evaluateGovernanceAction({ action: bindingAction, seenNonces: ['1', '2'], now: NOW }),
    { state: 'rejected', reason: 'nonce replayed' }
  )
})

test('rejects unknown fields so economic terms cannot be smuggled into a governance action', () => {
  assert.equal(validate({ ...bindingAction, fee: '2%' }), false)
  assert.equal(validate({ ...bindingAction, quorum: 1000 }), false)
  assert.equal(validate({ ...bindingAction, treasuryRouting: 'reserve' }), false)
})

test('rejects a provider capability id outside the manifest vocabulary', () => {
  assert.equal(
    validate({ ...bindingAction, provider: { id: 'clarity-executor', capabilityId: 'vote-cast' } }),
    false
  )
  assert.equal(
    validate({ ...bindingAction, provider: { id: 'clarity-executor', capabilityId: 'governance.proposal-execute' } }),
    true
  )
})

test('canonicalGovernancePayload is byte-exact and excludes the signature', () => {
  const payload = canonicalGovernancePayload(bindingAction)
  assert.equal(payload.toString('utf8'), CANONICAL_PAYLOAD)
  assert.ok(!payload.toString('utf8').includes('signature'))
  assert.ok(!payload.toString('utf8').includes('sig-placeholder'))
})

test('verifyGovernanceSignature accepts a valid secp256k1 signature', () => {
  assert.deepEqual(verifyGovernanceSignature(bindingAction, KEYRING), { ok: true })
})

test('verifyGovernanceSignature accepts a valid ed25519 signature', () => {
  const action: GovernanceAction = {
    ...bindingAction,
    signature: { algorithm: 'ed25519', keyId: 'key:steward-1', value: ED25519_SIGNATURE }
  }
  assert.deepEqual(verifyGovernanceSignature(action, ED25519_KEYRING), { ok: true })
})

test('rejects a binding action whose signature does not verify (tampered field)', () => {
  const tampered: GovernanceAction = { ...bindingAction, proposalDigest: `sha256:${'b'.repeat(64)}` }
  assert.deepEqual(
    evaluateGovernanceAction({ action: tampered, now: NOW, keyring: KEYRING }),
    { state: 'rejected', reason: 'signature invalid: signature does not verify against the action payload' }
  )
})

test('rejects a binding action whose keyId is not in the keyring', () => {
  const action: GovernanceAction = {
    ...bindingAction,
    signature: { algorithm: 'secp256k1', keyId: 'key:unknown', value: bindingAction.signature!.value }
  }
  assert.deepEqual(
    evaluateGovernanceAction({ action, now: NOW, keyring: KEYRING }),
    { state: 'rejected', reason: 'signature invalid: signature keyId is not in the keyring: key:unknown' }
  )
})

test('rejects a binding action with an unsupported algorithm', () => {
  const action: GovernanceAction = {
    ...bindingAction,
    signature: { algorithm: 'secp256k1-schnorr', keyId: 'key:steward-1', value: bindingAction.signature!.value }
  }
  assert.deepEqual(
    evaluateGovernanceAction({ action, now: NOW, keyring: KEYRING }),
    { state: 'rejected', reason: 'signature invalid: unsupported signature algorithm: secp256k1-schnorr' }
  )
})

test('rejects a binding action when the keyring entry algorithm mismatches', () => {
  const action: GovernanceAction = {
    ...bindingAction,
    signature: { algorithm: 'ed25519', keyId: 'key:steward-1', value: ED25519_SIGNATURE }
  }
  assert.deepEqual(
    evaluateGovernanceAction({ action, now: NOW, keyring: KEYRING }),
    { state: 'rejected', reason: 'signature invalid: signature algorithm does not match the keyring entry: ed25519' }
  )
})

test('rejects a binding action without a keyring', () => {
  assert.deepEqual(
    evaluateGovernanceAction({ action: bindingAction, now: NOW }),
    { state: 'rejected', reason: 'a binding action requires a keyring to verify its signature' }
  )
})

test('rejects a signature from a revoked key', () => {
  const keyring: Keyring = {
    'key:steward-1': { algorithm: 'secp256k1', publicKey: SECP256K1_PUBLIC_KEY, revoked: true }
  }
  assert.deepEqual(
    evaluateGovernanceAction({ action: bindingAction, now: NOW, keyring }),
    { state: 'rejected', reason: 'signature invalid: signature key is revoked: key:steward-1' }
  )
})

test('rejects a signature from an expired key', () => {
  const keyring: Keyring = {
    'key:steward-1': { algorithm: 'secp256k1', publicKey: SECP256K1_PUBLIC_KEY, validTo: '2020-01-01T00:00:00Z' }
  }
  assert.deepEqual(
    evaluateGovernanceAction({ action: bindingAction, now: NOW, keyring }),
    { state: 'rejected', reason: 'signature invalid: signature key has expired: key:steward-1' }
  )
})

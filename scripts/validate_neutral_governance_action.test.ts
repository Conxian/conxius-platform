import test from 'node:test'
import assert from 'node:assert/strict'
import Ajv2020 from 'ajv/dist/2020.js'
import addFormats from 'ajv-formats'
import schema from '../platform/neutral-governance-action.schema.json' with { type: 'json' }
import { evaluateGovernanceAction, type GovernanceAction } from './neutral-governance-action'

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
  anchor: { family: 'stacks', height: 180000 },
  signature: { algorithm: 'secp256k1', keyId: 'key:steward-1', value: 'sig-placeholder' }
}

const signalAction: GovernanceAction = {
  ...bindingAction,
  actionId: 'action:2026:00000002',
  idempotencyKey: 'idempotency:2026:00000002',
  binding: false,
  anchor: undefined,
  signature: undefined
}

test('accepts a binding action with anchor and signature', () => {
  assert.equal(validate(bindingAction), true)
  const outcome = evaluateGovernanceAction({ action: bindingAction, now: NOW })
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
  assert.equal(validate({ ...bindingAction, anchor: { family: 'stacks', height: 0 } }), false)
  assert.equal(validate({ ...bindingAction, anchor: { family: 'stacks' } }), false)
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

import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import schema from '../platform/provider-capability-manifest.schema.json' with { type: 'json' };

const FIXTURES = 'tests/fixtures/provider-capabilities';
const TAXONOMY = join(FIXTURES, 'taxonomy.fixture.json');
const NOW = '2026-11-29T12:00:00Z';

const ajv = new Ajv2020({ allErrors: true, strict: true });
addFormats(ajv);
const validate = ajv.compile(schema);

const manifests = readdirSync(FIXTURES).filter((name) => name.endsWith('.manifest.json'));
const load = (name: string) => JSON.parse(readFileSync(join(FIXTURES, name), 'utf-8'));
const valid = manifests.filter((name) => name.startsWith('valid-'));
const rejected = manifests.filter((name) => name.startsWith('rejected-'));

function runValidator(args: string[]): { ok: boolean; stderr: string } {
  try {
    execFileSync('python3', ['scripts/verify_provider_capabilities.py', '--now', NOW, '--taxonomy', TAXONOMY, ...args], {
      encoding: 'utf-8',
      stdio: ['ignore', 'pipe', 'pipe']
    });
    return { ok: true, stderr: '' };
  } catch (error) {
    const failure = error as { stderr?: string; stdout?: string };
    return { ok: false, stderr: `${failure.stderr ?? ''}${failure.stdout ?? ''}` };
  }
}

test('the contract schema compiles under strict draft 2020-12', () => {
  assert.equal(schema.$schema, 'https://json-schema.org/draft/2020-12/schema');
  assert.equal(schema.schemaVersion, undefined);
  assert.ok(Array.isArray(schema.required));
});

test('the fixture set covers both acceptance and rejection', () => {
  assert.ok(valid.length >= 2, 'expected at least two accepted fixtures');
  assert.ok(rejected.length >= 10, 'expected at least ten rejected fixtures');
});

for (const name of valid) {
  test(`schema accepts ${name}`, () => {
    assert.equal(validate(load(name)), true, JSON.stringify(validate.errors));
  });

  test(`validator accepts ${name}`, () => {
    const result = runValidator([join(FIXTURES, name)]);
    assert.equal(result.ok, true, result.stderr);
  });
}

for (const name of rejected) {
  test(`validator rejects ${name}`, () => {
    const result = runValidator([join(FIXTURES, name)]);
    assert.equal(result.ok, false, `${name} should have been rejected`);
    assert.match(result.stderr, /REJECTED/);
  });
}

test('rejections carry a specific reason, not a generic failure', () => {
  const expectations: Record<string, RegExp> = {
    'rejected-aggregate-only.manifest.json': /aggregateOnly must be false/,
    'rejected-cross-provider-ownership.manifest.json': /does not match the manifest provider/,
    'rejected-custody.manifest.json': /custody must be false/,
    'rejected-duplicate-capability.manifest.json': /is duplicated/,
    'rejected-governance-taxonomy-drift.manifest.json': /not pinned .* contract drift/,
    'rejected-healthy-without-integration.manifest.json': /healthy without integration evidence/,
    'rejected-production-without-evidence.manifest.json': /production-supported without evidence/,
    'rejected-stale-evidence.manifest.json': /evidence is stale/,
    'rejected-taxonomy-drift.manifest.json': /not pinned .* contract drift/,
    'rejected-unbound-digest.manifest.json': /capabilityDigest does not match/,
    'rejected-unsigned.manifest.json': /signature/
  };
  for (const [name, pattern] of Object.entries(expectations)) {
    const result = runValidator([join(FIXTURES, name)]);
    assert.equal(result.ok, false, name);
    assert.match(result.stderr, pattern, `${name} rejection reason`);
  }
});

test('schema rejects an unknown top-level field', () => {
  const document = load('valid-unproven.manifest.json');
  assert.equal(validate({ ...document, extraClaim: true }), false);
});

test('schema requires aggregateOnly to be literally false', () => {
  const document = load('valid-unproven.manifest.json');
  const capability = { ...document.capabilities[0], aggregateOnly: true };
  assert.equal(validate({ ...document, capabilities: [capability] }), false);
});

test('schema requires custody to be literally false', () => {
  const document = load('valid-unproven.manifest.json');
  const capability = { ...document.capabilities[0], custody: true };
  assert.equal(validate({ ...document, capabilities: [capability] }), false);
});

test('the live taxonomy pins nothing, so any manifest fails closed', () => {
  const result = runValidator(['--taxonomy', 'platform/provider-taxonomy.lock.json', join(FIXTURES, 'valid-unproven.manifest.json')]);
  assert.equal(result.ok, false);
  assert.match(result.stderr, /not pinned/);
});

test('the live manifest directory validates under the live taxonomy', () => {
  // The directory is allowed to contain manifests; what it may never contain is a
  // manifest the platform cannot verify. Live manifests must be checked against the
  // live taxonomy, not the fixture one, or the check proves nothing.
  try {
    execFileSync('python3', ['scripts/verify_provider_capabilities.py'], {
      encoding: 'utf-8',
      stdio: ['ignore', 'pipe', 'pipe']
    });
  } catch (error) {
    const failure = error as { stderr?: string; stdout?: string };
    assert.fail(`${failure.stderr ?? ''}${failure.stdout ?? ''}`);
  }
});

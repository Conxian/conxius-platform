import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, rmSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { KnowledgeStore, validateEntry } from './knowledge-store';
import { detectAPIConvention, detectTestRatioGap, detectWorkflowPattern, scanCodebase } from './detect-patterns';

const validEntry = {
  id: 'pattern-test-entry',
  category: 'pattern' as const,
  source: 'internal' as const,
  data: { type: 'unit-test' },
  confidence: 0.9,
  lastUpdated: '2026-11-29T00:00:00.000Z',
  tags: ['test'],
  evidence: ['scripts/kb/knowledge-store.test.ts']
};

function withStore(contents: unknown, run: (path: string) => void): void {
  const dir = mkdtempSync(join(tmpdir(), 'kb-store-'));
  const path = join(dir, '.knowledge-store.json');
  writeFileSync(path, JSON.stringify(contents));
  try {
    run(path);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test('validateEntry accepts a canonical entry', () => {
  assert.deepEqual(validateEntry(validEntry), []);
});

test('validateEntry rejects the ad-hoc shape that used type/confidenceScore', () => {
  const adHoc = { id: 'x', type: 'pattern', confidenceScore: 0.95, lastUpdated: '2026-09-12T12:07:54Z', tags: [] };
  const reasons = validateEntry(adHoc);
  assert.ok(reasons.some((reason) => reason.includes('category')));
  assert.ok(reasons.some((reason) => reason.includes('confidence')));
  assert.ok(reasons.some((reason) => reason.includes('source')));
});

test('validateEntry rejects out-of-range and non-finite confidence', () => {
  assert.equal(validateEntry({ ...validEntry, confidence: 1.5 }).length > 0, true);
  assert.equal(validateEntry({ ...validEntry, confidence: Number.NaN }).length > 0, true);
  assert.equal(validateEntry({ ...validEntry, confidence: '0.9' }).length > 0, true);
});

test('validateEntry rejects unknown category and source', () => {
  assert.equal(validateEntry({ ...validEntry, category: 'undefined' }).length > 0, true);
  assert.equal(validateEntry({ ...validEntry, source: 'undefined' }).length > 0, true);
});

test('a malformed entry is quarantined instead of poisoning avgConfidence', () => {
  withStore(
    {
      entries: {
        [validEntry.id]: validEntry,
        'pattern-ad-hoc': { id: 'pattern-ad-hoc', type: 'pattern', confidenceScore: 0.95, lastUpdated: '2026-09-12T12:07:54Z', tags: [] }
      },
      relationships: {},
      version: 2,
      lastSync: '2026-11-29T00:00:00.000Z'
    },
    (path) => {
      const store = new KnowledgeStore(path);
      const stats = store.getStats();
      assert.equal(stats.total, 1);
      assert.equal(stats.quarantinedCount, 1);
      assert.equal(Number.isFinite(stats.avgConfidence), true);
      assert.equal(stats.avgConfidence, 0.9);
      assert.deepEqual(store.getQuarantined().map((entry) => entry.id), ['pattern-ad-hoc']);
    }
  );
});

test('an entry whose id disagrees with its key is quarantined', () => {
  withStore({ entries: { 'wrong-key': validEntry }, relationships: {}, version: 1, lastSync: '2026-11-29T00:00:00.000Z' }, (path) => {
    const store = new KnowledgeStore(path);
    assert.equal(store.getStats().total, 0);
    assert.equal(store.getStats().quarantinedCount, 1);
  });
});

test('add() refuses to persist an invalid entry', () => {
  withStore({ entries: {}, relationships: {}, version: 1, lastSync: '2026-11-29T00:00:00.000Z' }, (path) => {
    const store = new KnowledgeStore(path);
    assert.throws(() => store.add({ ...validEntry, confidence: Number.NaN }), /refusing to store invalid knowledge entry/);
  });
});

test('a store with a non-object payload is treated as empty rather than crashing', () => {
  withStore([1, 2, 3], (path) => {
    const store = new KnowledgeStore(path);
    assert.equal(store.getStats().total, 0);
  });
});

test('detectAPIConvention measures real auth-guard usage', () => {
  const dir = mkdtempSync(join(tmpdir(), 'kb-routes-'));
  try {
    mkdirSync(join(dir, 'a'), { recursive: true });
    mkdirSync(join(dir, 'b'), { recursive: true });
    writeFileSync(join(dir, 'a', 'route.ts'), 'export async function GET() { validateAdminAuth(); }');
    writeFileSync(join(dir, 'b', 'route.ts'), 'export async function GET() { return new Response("x"); }');

    const { routeFiles } = scanCodebase(dir);
    const entry = detectAPIConvention(routeFiles);
    assert.ok(entry);
    assert.equal(entry.data.apiRoutes, 2);
    assert.equal(entry.data.guardedRoutes, 1);
    assert.equal(entry.data.unguardedRoutes, 1);
    assert.equal(entry.data.coverage, 0.5);
    assert.match(String(entry.data.convention), /1 of 2 route handlers/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('detectAPIConvention reports nothing when no route uses the guard', () => {
  const dir = mkdtempSync(join(tmpdir(), 'kb-routes-none-'));
  try {
    writeFileSync(join(dir, 'route.ts'), 'export async function GET() {}');
    const entry = detectAPIConvention(scanCodebase(dir).routeFiles);
    assert.equal(entry, null);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('the test-ratio gap never claims measured coverage', () => {
  const entry = detectTestRatioGap(1, 10);
  assert.ok(entry);
  assert.equal(entry.data.type, 'test-file-ratio');
  assert.equal(entry.data.ratio, 0.1);
  assert.match(String(entry.data.notMeasured), /coverage/);
  assert.equal(entry.evidence.some((item) => item.startsWith('Coverage:')), false);
  assert.equal(detectTestRatioGap(5, 10), null);
});

test('workflow detection reports the observed count without a maturity claim', () => {
  const entry = detectWorkflowPattern(3);
  assert.ok(entry);
  assert.equal(entry.data.count, 3);
  assert.equal('maturity' in entry.data, false);
  assert.equal(detectWorkflowPattern(0), null);
});

test('the checked-in knowledge store is structurally valid', () => {
  const store = new KnowledgeStore();
  assert.equal(store.getQuarantined().length, 0, 'checked-in store must contain no quarantined entries');
  assert.ok(store.getStats().total > 0);
  assert.equal(Number.isFinite(store.getStats().avgConfidence), true);
});

test('compact() supersedes stale duplicate claims and keeps the newest', () => {
  const older = { ...validEntry, id: 'pattern-old', lastUpdated: '2026-01-01T00:00:00.000Z', data: { type: 'api-auth', guardedRoutes: 1 } };
  const newer = { ...validEntry, id: 'pattern-new', lastUpdated: '2026-11-29T00:00:00.000Z', data: { type: 'api-auth', guardedRoutes: 29 } };
  withStore(
    { entries: { [older.id]: older, [newer.id]: newer }, relationships: {}, version: 2, lastSync: '2026-11-29T00:00:00.000Z' },
    (path) => {
      const store = new KnowledgeStore(path);
      assert.deepEqual(store.getConflicts(), { 'pattern:api-auth': ['pattern-old', 'pattern-new'] });

      const { removed } = store.compact();
      assert.deepEqual(removed, [{ id: 'pattern-old', supersededBy: 'pattern-new' }]);
      assert.deepEqual(store.getConflicts(), {});
      assert.equal(store.getStats().total, 1);
      assert.equal(store.get('pattern-new')?.data.guardedRoutes, 29);
    }
  );
});

test('compact() keeps distinct claims and entries keyed by title', () => {
  const a = { ...validEntry, id: 'metric-a', category: 'metric' as const, data: { title: 'Alpha' } };
  const b = { ...validEntry, id: 'metric-b', category: 'metric' as const, data: { title: 'Beta' } };
  withStore(
    { entries: { [a.id]: a, [b.id]: b }, relationships: {}, version: 2, lastSync: '2026-11-29T00:00:00.000Z' },
    (path) => {
      const store = new KnowledgeStore(path);
      assert.deepEqual(store.getConflicts(), {});
      assert.deepEqual(store.compact().removed, []);
      assert.equal(store.getStats().total, 2);
    }
  );
});

test('compact() is idempotent on the checked-in store', () => {
  const store = new KnowledgeStore();
  assert.deepEqual(store.compact().removed, []);
  assert.deepEqual(store.getConflicts(), {});
});

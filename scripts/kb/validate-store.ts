#!/usr/bin/env -S pnpm exec tsx
/**
 * Knowledge store integrity gate.
 *
 * Fails closed when the self-evolving knowledge base contains structurally
 * invalid entries. A quarantined entry is never aggregated, so leaving one in
 * the store silently understates the knowledge base instead of reporting a
 * defect.
 */

import { existsSync } from 'fs';
import { KnowledgeStore } from './knowledge-store';

const STORE_PATH = process.argv[2] ?? '.knowledge-store.json';

function main(): number {
  if (!existsSync(STORE_PATH)) {
    console.error(`knowledge-store: missing ${STORE_PATH}`);
    return 1;
  }

  const store = new KnowledgeStore(STORE_PATH);
  const stats = store.getStats();
  const quarantined = store.getQuarantined();
  const conflicts = store.getConflicts();

  if (stats.total === 0) {
    console.error(`knowledge-store: ${STORE_PATH} contains no valid entries`);
    return 1;
  }
  if (!Number.isFinite(stats.avgConfidence)) {
    console.error('knowledge-store: average confidence is not finite');
    return 1;
  }
  if (quarantined.length > 0) {
    console.error(`knowledge-store: ${quarantined.length} invalid entr${quarantined.length === 1 ? 'y' : 'ies'} quarantined:`);
    for (const entry of quarantined) {
      console.error(`  - ${entry.id}: ${entry.reasons.join('; ')}`);
    }
    return 1;
  }
  if (Object.keys(conflicts).length > 0) {
    console.error('knowledge-store: conflicting entries assert the same claim more than once:');
    for (const [key, ids] of Object.entries(conflicts)) {
      console.error(`  - ${key}: ${ids.join(', ')}`);
    }
    console.error('  Resolve with: pnpm run kb:compact');
    return 1;
  }

  const categories = Object.entries(stats.byCategory)
    .map(([category, count]) => `${category}=${count}`)
    .join(', ');
  console.log(`knowledge-store: PASS (${stats.total} entries, ${categories}, avgConfidence=${stats.avgConfidence.toFixed(3)})`);
  return 0;
}

process.exitCode = main();

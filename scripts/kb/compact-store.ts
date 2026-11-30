#!/usr/bin/env -S pnpm exec tsx
/**
 * Compact the knowledge store by superseding stale duplicate claims.
 *
 * Repeated detection runs used to append a new entry per run, so the same claim
 * existed several times with different numbers and the update generator emitted
 * all of them as contradictory proposals.
 */

import { KnowledgeStore } from './knowledge-store';

const STORE_PATH = process.argv[2] ?? '.knowledge-store.json';

const store = new KnowledgeStore(STORE_PATH);
const before = store.getStats().total;
const { removed } = store.compact();
const after = store.getStats().total;

if (removed.length === 0) {
  console.log(`knowledge-store: already compact (${before} entries)`);
} else {
  console.log(`knowledge-store: superseded ${removed.length} stale entr${removed.length === 1 ? 'y' : 'ies'} (${before} -> ${after})`);
  for (const item of removed) console.log(`  - ${item.id} superseded by ${item.supersededBy}`);
}

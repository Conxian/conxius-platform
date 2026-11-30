/**
 * Knowledge Store - Self-Evolving Knowledge Base
 * 
 * Provides persistent storage for knowledge entries with
 * versioning, relationships, and query capabilities.
 */

import { readFileSync, writeFileSync, existsSync } from 'fs';

export interface KnowledgeEntry {
  id: string;
  category: 'pattern' | 'gap' | 'insight' | 'metric' | 'research';
  source: 'internal' | 'external' | 'agent' | 'synthesis';
  data: Record<string, unknown>;
  confidence: number;
  lastUpdated: string;
  tags: string[];
  evidence: string[];
}

export interface QuarantinedEntry {
  id: string;
  reasons: string[];
  raw: unknown;
}

export interface KnowledgeGraph {
  entries: Record<string, KnowledgeEntry>;
  relationships: Record<string, string[]>;
  version: number;
  lastSync: string;
  quarantined?: QuarantinedEntry[];
}

const CATEGORIES = ['pattern', 'gap', 'insight', 'metric', 'research'] as const;
const SOURCES = ['internal', 'external', 'agent', 'synthesis'] as const;

const STORE_PATH = '.knowledge-store.json';

/**
 * Structural validation for a knowledge entry. A malformed entry must never
 * reach aggregation: a non-numeric `confidence` silently turns every average
 * into NaN, which serialises to `null` and reads as "no data" rather than
 * "corrupt data".
 */
export function validateEntry(value: unknown): string[] {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return ['entry must be an object'];
  const entry = value as Record<string, unknown>;
  const reasons: string[] = [];
  if (typeof entry.id !== 'string' || !entry.id.trim()) reasons.push('missing id');
  if (!CATEGORIES.includes(entry.category as (typeof CATEGORIES)[number])) {
    reasons.push(`invalid category ${JSON.stringify(entry.category)} (expected one of ${CATEGORIES.join(', ')})`);
  }
  if (!SOURCES.includes(entry.source as (typeof SOURCES)[number])) {
    reasons.push(`invalid source ${JSON.stringify(entry.source)} (expected one of ${SOURCES.join(', ')})`);
  }
  if (typeof entry.confidence !== 'number' || !Number.isFinite(entry.confidence) || entry.confidence < 0 || entry.confidence > 1) {
    reasons.push(`invalid confidence ${JSON.stringify(entry.confidence)} (expected a number in [0, 1])`);
  }
  if (typeof entry.data !== 'object' || entry.data === null || Array.isArray(entry.data)) reasons.push('data must be an object');
  if (typeof entry.lastUpdated !== 'string' || Number.isNaN(Date.parse(entry.lastUpdated))) reasons.push('invalid lastUpdated timestamp');
  if (!Array.isArray(entry.tags) || entry.tags.some((tag) => typeof tag !== 'string')) reasons.push('tags must be a string array');
  if (!Array.isArray(entry.evidence) || entry.evidence.some((item) => typeof item !== 'string')) reasons.push('evidence must be a string array');
  return reasons;
}

export class KnowledgeStore {
  private graph: KnowledgeGraph;

  constructor(storePath: string = STORE_PATH) {
    this.storePath = storePath;
    this.graph = this.load();
  }

  private readonly storePath: string;

  private load(): KnowledgeGraph {
    if (!existsSync(this.storePath)) return this.createEmpty();
    let parsed: unknown;
    try {
      parsed = JSON.parse(readFileSync(this.storePath, 'utf-8'));
    } catch {
      return this.createEmpty();
    }
    return this.normalise(parsed);
  }

  /** Separate structurally invalid entries so they are visible instead of poisoning stats. */
  private normalise(parsed: unknown): KnowledgeGraph {
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return this.createEmpty();
    const source = parsed as Partial<KnowledgeGraph>;
    const rawEntries = typeof source.entries === 'object' && source.entries !== null ? source.entries : {};
    const entries: Record<string, KnowledgeEntry> = {};
    const quarantined: QuarantinedEntry[] = [];

    for (const [key, value] of Object.entries(rawEntries as Record<string, unknown>)) {
      const reasons = validateEntry(value);
      if (reasons.length > 0) {
        quarantined.push({ id: key, reasons, raw: value });
        continue;
      }
      const entry = value as KnowledgeEntry;
      if (entry.id !== key) quarantined.push({ id: key, reasons: [`entry id ${JSON.stringify(entry.id)} does not match its key`], raw: value });
      else entries[key] = entry;
    }

    const relationships: Record<string, string[]> = {};
    for (const [key, value] of Object.entries((source.relationships ?? {}) as Record<string, unknown>)) {
      if (Array.isArray(value) && value.every((item) => typeof item === 'string')) relationships[key] = value as string[];
    }

    return {
      entries,
      relationships,
      version: typeof source.version === 'number' ? source.version : 1,
      lastSync: typeof source.lastSync === 'string' ? source.lastSync : new Date().toISOString(),
      quarantined
    };
  }

  private createEmpty(): KnowledgeGraph {
    return {
      entries: {},
      relationships: {},
      version: 1,
      lastSync: new Date().toISOString()
    };
  }

  private save(): void {
    this.graph.lastSync = new Date().toISOString();
    writeFileSync(this.storePath, JSON.stringify(this.graph, null, 2));
  }

  add(entry: KnowledgeEntry): void {
    const reasons = validateEntry(entry);
    if (reasons.length > 0) throw new Error(`refusing to store invalid knowledge entry ${entry?.id ?? '<unknown>'}: ${reasons.join('; ')}`);
    entry.lastUpdated = new Date().toISOString();
    this.graph.entries[entry.id] = entry;
    this.graph.relationships[entry.id] = [];
    this.graph.version++;
    this.save();
  }

  addWithRelation(entry: KnowledgeEntry, relatedIds: string[]): void {
    this.add(entry);
    this.graph.relationships[entry.id] = relatedIds;
    // Add reverse relationships
    for (const relatedId of relatedIds) {
      if (!this.graph.relationships[relatedId]) {
        this.graph.relationships[relatedId] = [];
      }
      if (!this.graph.relationships[relatedId].includes(entry.id)) {
        this.graph.relationships[relatedId].push(entry.id);
      }
    }
    this.save();
  }

  get(id: string): KnowledgeEntry | null {
    return this.graph.entries[id] || null;
  }

  query(filter: {
    category?: KnowledgeEntry['category'];
    source?: KnowledgeEntry['source'];
    tags?: string[];
    minConfidence?: number;
    since?: string;
  }): KnowledgeEntry[] {
    return Object.values(this.graph.entries).filter(entry => {
      if (filter.category && entry.category !== filter.category) return false;
      if (filter.source && entry.source !== filter.source) return false;
      if (filter.minConfidence && entry.confidence < filter.minConfidence) return false;
      if (filter.since && entry.lastUpdated < filter.since) return false;
      if (filter.tags && !filter.tags.some(tag => entry.tags.includes(tag))) return false;
      return true;
    });
  }

  getRelated(id: string): KnowledgeEntry[] {
    const relatedIds = this.graph.relationships[id] || [];
    return relatedIds.map(id => this.graph.entries[id]).filter(Boolean);
  }

  update(id: string, updates: Partial<KnowledgeEntry>): void {
    const entry = this.graph.entries[id];
    if (entry) {
      Object.assign(entry, updates, { lastUpdated: new Date().toISOString() });
      this.graph.version++;
      this.save();
    }
  }

  remove(id: string): void {
    delete this.graph.entries[id];
    delete this.graph.relationships[id];
    // Remove from all relationships
    for (const relatedIds of Object.values(this.graph.relationships)) {
      const index = relatedIds.indexOf(id);
      if (index > -1) relatedIds.splice(index, 1);
    }
    this.graph.version++;
    this.save();
  }

  getStats(): {
    total: number;
    byCategory: Record<string, number>;
    bySource: Record<string, number>;
    avgConfidence: number;
    quarantinedCount: number;
    lastSync: string;
  } {
    const entries = Object.values(this.graph.entries);
    const byCategory: Record<string, number> = {};
    const bySource: Record<string, number> = {};
    let totalConfidence = 0;

    for (const entry of entries) {
      byCategory[entry.category] = (byCategory[entry.category] || 0) + 1;
      bySource[entry.source] = (bySource[entry.source] || 0) + 1;
      totalConfidence += entry.confidence;
    }

    return {
      total: entries.length,
      byCategory,
      bySource,
      avgConfidence: entries.length ? totalConfidence / entries.length : 0,
      quarantinedCount: this.graph.quarantined?.length ?? 0,
      lastSync: this.graph.lastSync
    };
  }

  /** Structurally invalid entries excluded from the graph, with their rejection reasons. */
  getQuarantined(): QuarantinedEntry[] {
    return this.graph.quarantined ?? [];
  }

  /**
   * Identity used to decide which of two entries is the same claim. Repeated
   * detection runs previously created a new entry per run, so the store
   * accumulated the same claim with different numbers and the generator emitted
   * all of them as contradictory proposals.
   */
  static logicalKey(entry: KnowledgeEntry): string {
    const data = entry.data as Record<string, unknown>;
    if (typeof data.type === 'string' && data.type.trim()) return `${entry.category}:${data.type}`;
    if (typeof data.title === 'string' && data.title.trim()) return `${entry.category}:${entry.source}:${data.title}`;
    return `${entry.category}:${entry.source}`;
  }

  /** Group entries that assert the same claim, most recent first. */
  getConflicts(): Record<string, string[]> {
    const groups: Record<string, string[]> = {};
    for (const entry of Object.values(this.graph.entries)) {
      const key = KnowledgeStore.logicalKey(entry);
      (groups[key] ??= []).push(entry.id);
    }
    for (const key of Object.keys(groups)) {
      if (groups[key].length < 2) delete groups[key];
    }
    return groups;
  }

  /** Drop superseded duplicates, keeping only the most recently updated claim per logical key. */
  compact(): { removed: { id: string; supersededBy: string }[] } {
    const newest = new Map<string, KnowledgeEntry>();
    for (const entry of Object.values(this.graph.entries)) {
      const key = KnowledgeStore.logicalKey(entry);
      const current = newest.get(key);
      if (!current || entry.lastUpdated > current.lastUpdated) newest.set(key, entry);
    }

    const keep = new Set(Array.from(newest.values()).map((entry) => entry.id));
    const removed: { id: string; supersededBy: string }[] = [];

    for (const entry of Object.values(this.graph.entries)) {
      if (keep.has(entry.id)) continue;
      const key = KnowledgeStore.logicalKey(entry);
      removed.push({ id: entry.id, supersededBy: newest.get(key)!.id });
      delete this.graph.entries[entry.id];
      delete this.graph.relationships[entry.id];
      for (const relatedIds of Object.values(this.graph.relationships)) {
        const index = relatedIds.indexOf(entry.id);
        if (index > -1) relatedIds.splice(index, 1);
      }
    }

    if (removed.length > 0) {
      this.graph.version++;
      this.save();
    }
    return { removed };
  }

  /** Re-insert a repaired entry and drop it from quarantine. */
  restore(id: string, entry: KnowledgeEntry): void {
    this.add(entry);
    this.graph.quarantined = (this.graph.quarantined ?? []).filter((item) => item.id !== id);
    this.save();
  }

  export(): KnowledgeGraph {
    return this.graph;
  }

  import(graph: KnowledgeGraph): void {
    this.graph = graph;
    this.save();
  }

  // Utility: Generate unique ID
  static generateId(category: string, source: string): string {
    const timestamp = Date.now().toString(36);
    const hash = Math.random().toString(36).substring(2, 8);
    return `${category}-${source}-${timestamp}-${hash}`;
  }
}

export const knowledgeStore = new KnowledgeStore();

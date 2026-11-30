#!/usr/bin/env -S pnpm exec tsx
/**
 * KB Update Generator
 * 
 * Generates proposed updates to AGENTS.md based on
 * accumulated knowledge entries.
 */

import { readFileSync, existsSync } from 'fs';
import { knowledgeStore } from './knowledge-store';

export interface KBUpdate {
  section: string;
  current: string;
  proposed: string;
  evidence: string[];
  confidence: number;
  priority: 'critical' | 'high' | 'medium' | 'low';
  /** True when AGENTS.md has no heading for this section, so the update would create one. */
  createsSection: boolean;
}

const AGENTS_PATH = 'AGENTS.md';

/**
 * Read the current value of a section from AGENTS.md so proposals diff against
 * reality. The previous implementation hardcoded the "current" strings, so
 * every proposal claimed a stale baseline even after the document changed.
 */
export function resolveCurrentSection(section: string, document?: string): string | null {
  const source = document ?? (existsSync(AGENTS_PATH) ? readFileSync(AGENTS_PATH, 'utf-8') : '');
  if (!source) return null;
  const lines = source.split('\n');
  const headingIndex = lines.findIndex(
    (line) => /^#{1,6}\s/.test(line) && line.toLowerCase().includes(section.toLowerCase())
  );
  if (headingIndex === -1) return null;
  const body: string[] = [];
  for (const line of lines.slice(headingIndex + 1)) {
    if (/^#{1,6}\s/.test(line)) break;
    if (line.trim()) body.push(line.trim());
  }
  return body.length > 0 ? body.join('\n') : null;
}

function sectionContext(section: string): { current: string; createsSection: boolean } {
  const resolved = resolveCurrentSection(section);
  return resolved === null
    ? { current: '(section not present in AGENTS.md)', createsSection: true }
    : { current: resolved, createsSection: false };
}

function generateMetricUpdates(): KBUpdate[] {
  const updates: KBUpdate[] = [];
  
  // Get latest metrics
  const metricEntries = knowledgeStore.query({ 
    category: 'metric',
    minConfidence: 0.8
  });
  
  if (metricEntries.length === 0) return updates;
  
  const latest = metricEntries.sort((a, b) => 
    b.lastUpdated.localeCompare(a.lastUpdated)
  )[0];
  
  const data = latest.data as Record<string, unknown>;
  
  // API Routes update
  if (data.apiRoutes !== undefined) {
    const section = 'Complete API Surface';
    updates.push({
      section,
      ...sectionContext(section),
      proposed: `~${data.apiRoutes as number} route handlers + 2 public frames`,
      evidence: [`Auto-detected: ${data.apiRoutes} route.ts files`],
      confidence: latest.confidence,
      priority: 'low'
    });
  }
  
  // Workflows update
  if (data.workflows !== undefined) {
    const section = 'CI Workflows';
    updates.push({
      section,
      ...sectionContext(section),
      proposed: `~${data.workflows} custom workflows`,
      evidence: [`Auto-detected: ${data.workflows} workflow files`],
      confidence: latest.confidence,
      priority: 'low'
    });
  }
  
  // Test-file ratio update. Not coverage: no coverage instrumentation is collected.
  if (typeof data.testFiles === 'number' && typeof data.tsFiles === 'number') {
    const section = 'Test File Ratio';
    updates.push({
      section,
      ...sectionContext(section),
      proposed: `~${data.testFiles} test files across ${data.tsFiles} TypeScript files (structural ratio, not measured coverage)`,
      evidence: [`Auto-detected: ${data.testFiles} test files, ${data.tsFiles} TS files`],
      confidence: latest.confidence,
      priority: 'low'
    });
  }
  
  return updates;
}

function generateGapUpdates(): KBUpdate[] {
  const updates: KBUpdate[] = [];
  
  const gapEntries = knowledgeStore.query({ 
    category: 'gap',
    minConfidence: 0.8
  });
  
  for (const entry of gapEntries) {
    const data = entry.data as Record<string, unknown>;
    
    updates.push({
      section: 'Key Gaps Still Open',
      ...sectionContext('Key Gaps Still Open'),
      proposed: `- **${data.type}**: ${data.recommendation || 'Detected gap'}`,
      evidence: entry.evidence,
      confidence: entry.confidence,
      priority: data.type === 'security' ? 'critical' : 'medium'
    });
  }
  
  return updates;
}

function generatePatternUpdates(): KBUpdate[] {
  const updates: KBUpdate[] = [];
  
  const patternEntries = knowledgeStore.query({ 
    category: 'pattern',
    minConfidence: 0.85
  });
  
  for (const entry of patternEntries) {
    const data = entry.data as Record<string, unknown>;
    
    updates.push({
      section: 'Reusable Patterns',
      ...sectionContext('Reusable Patterns'),
      proposed: `${data.type ?? data.title ?? entry.id}: ${data.description || data.convention || 'Detected pattern'}`,
      evidence: entry.evidence,
      confidence: entry.confidence,
      priority: 'low'
    });
  }
  
  return updates;
}

function generateInsightUpdates(): KBUpdate[] {
  const updates: KBUpdate[] = [];
  
  const insightEntries = knowledgeStore.query({ 
    category: 'insight',
    minConfidence: 0.8
  });
  
  // Get recent insights
  const recent = insightEntries
    .sort((a, b) => b.lastUpdated.localeCompare(a.lastUpdated))
    .slice(0, 3);
  
  for (const entry of recent) {
    const data = entry.data as Record<string, unknown>;
    
    updates.push({
      section: 'Agent Learnings',
      ...sectionContext('Agent Learnings'),
      proposed: `- **Auto-detected**: ${data.summary || JSON.stringify(data).substring(0, 100)}`,
      evidence: entry.evidence,
      confidence: entry.confidence,
      priority: 'medium'
    });
  }
  
  return updates;
}

function generateAllUpdates(): KBUpdate[] {
  const all = [
    ...generateMetricUpdates(),
    ...generateGapUpdates(),
    ...generatePatternUpdates(),
    ...generateInsightUpdates()
  ].sort((a, b) => {
    const priorityOrder = { critical: 0, high: 1, medium: 2, low: 3 };
    return priorityOrder[a.priority] - priorityOrder[b.priority];
  });

  const seen = new Set<string>();
  const deduplicated: KBUpdate[] = [];

  for (const update of all) {
    const key = `${update.section}::${update.proposed}`;
    if (!seen.has(key)) {
      seen.add(key);
      deduplicated.push(update);
    }
  }

  return deduplicated;
}

function formatUpdatePR(): string {
  const updates = generateAllUpdates();
  
  if (updates.length === 0) {
    return '## Knowledge Base Update\n\nNo significant updates detected this cycle.';
  }
  
  const highPriority = updates.filter(u => u.priority === 'critical' || u.priority === 'high');
  const mediumPriority = updates.filter(u => u.priority === 'medium');
  const lowPriority = updates.filter(u => u.priority === 'low');
  
  let body = '## Knowledge Base Self-Evolution Update\n\n';
  body += `Generated: ${new Date().toISOString()}\n\n`;
  body += `Total updates: ${updates.length}\n\n`;
  
  if (highPriority.length > 0) {
    body += '### 🔴 Critical/High Priority\n\n';
    for (const update of highPriority) {
      body += `#### ${update.section}\n`;
      body += `- **Current**: ${update.current}${update.createsSection ? ' (new section)' : ''}\n`;
      body += `- **Proposed**: ${update.proposed}\n`;
      body += `- **Confidence**: ${(update.confidence * 100).toFixed(0)}%\n`;
      body += `- **Evidence**: ${update.evidence.join(', ')}\n\n`;
    }
  }
  
  if (mediumPriority.length > 0) {
    body += '### 🟡 Medium Priority\n\n';
    for (const update of mediumPriority) {
      body += `- **${update.section}**: ${update.proposed}\n`;
    }
    body += '\n';
  }
  
  if (lowPriority.length > 0) {
    body += '### 🟢 Low Priority (Info Only)\n\n';
    for (const update of lowPriority) {
      body += `- ${update.section}: ${update.proposed}\n`;
    }
    body += '\n';
  }
  
  body += '---\n\n';
  body += 'This PR was auto-generated by the self-evolving knowledge base system.\n';
  body += 'Review changes before merging.\n';
  
  return body;
}

async function generateUpdates(): Promise<void> {
  console.log('🔄 Generating KB updates...');
  
  const updates = generateAllUpdates();
  
  console.log(`\n📊 Update Summary:`);
  console.log(`   Total updates: ${updates.length}`);
  console.log(`   Critical/High: ${updates.filter(u => u.priority === 'critical' || u.priority === 'high').length}`);
  console.log(`   Medium: ${updates.filter(u => u.priority === 'medium').length}`);
  console.log(`   Low: ${updates.filter(u => u.priority === 'low').length}`);
  
  if (updates.length > 0) {
    console.log('\n📝 PR Body Preview:');
    console.log('─'.repeat(50));
    console.log(formatUpdatePR().substring(0, 500) + '...');
  }
  
  // Store updates for PR creation
  const updatesJson = JSON.stringify(updates, null, 2);
  const { writeFileSync } = await import('fs');
  writeFileSync('.kb-updates.json', updatesJson);
  
  console.log('\n✅ Updates written to .kb-updates.json');
}

if (require.main === module) {
  generateUpdates().catch(console.error);
}

export { generateAllUpdates, formatUpdatePR, generateUpdates };

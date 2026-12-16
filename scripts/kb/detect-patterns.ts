#!/usr/bin/env -S pnpm exec tsx
/**
 * Pattern Detection Engine
 *
 * Analyzes code and activity patterns to identify
 * trends, conventions, and anomalies.
 */

import { knowledgeStore, KnowledgeEntry } from './knowledge-store';
import { readFileSync, readdirSync, statSync } from 'fs';
import { join } from 'path';

interface CodeMetrics {
  totalFiles: number;
  tsFiles: number;
  testFiles: number;
  apiRoutes: number;
  pages: number;
  workflows: number;
  avgFileSize: number;
  largestFiles: { path: string; size: number }[];
}

interface ScanResult {
  metrics: CodeMetrics;
  /** Route handler files, kept so the auth convention is measured instead of assumed. */
  routeFiles: string[];
}

function scanCodebase(root: string): ScanResult {
  const metrics: CodeMetrics = {
    totalFiles: 0,
    tsFiles: 0,
    testFiles: 0,
    apiRoutes: 0,
    pages: 0,
    workflows: 0,
    avgFileSize: 0,
    largestFiles: []
  };

  const allFiles: { path: string; size: number }[] = [];
  const routeFiles: string[] = [];

  function scan(dir: string): void {
    let entries: string[];
    try {
      entries = readdirSync(dir);
    } catch {
      return;
    }

    for (const entry of entries) {
      // Build outputs are not source. Without these the metric reported a 32MB
      // turbopack cache blob as the "largest file" and inflated totalFiles.
      if (
        entry === 'node_modules' ||
        entry === '.git' ||
        entry === 'target' ||
        entry === '.next' ||
        entry === 'dist' ||
        entry === '.turbo' ||
        entry === 'coverage' ||
        entry === '__pycache__' ||
        entry === '.venv'
      ) {
        continue;
      }

      const fullPath = join(dir, entry);
      let stat: ReturnType<typeof statSync>;
      try {
        stat = statSync(fullPath);
      } catch {
        continue;
      }

      if (stat.isDirectory()) {
        scan(fullPath);
      } else if (stat.isFile()) {
        metrics.totalFiles++;
        allFiles.push({ path: fullPath, size: stat.size });

        if (entry.endsWith('.ts') || entry.endsWith('.tsx')) {
          metrics.tsFiles++;
          if (entry.includes('.test.') || entry.includes('.spec.')) {
            metrics.testFiles++;
          }
        }

        if (entry === 'route.ts') {
          metrics.apiRoutes++;
          routeFiles.push(fullPath);
        }
        if (entry === 'page.tsx') metrics.pages++;
        if (entry.endsWith('.yml') && dir.includes('.github/workflows')) {
          metrics.workflows++;
        }
      }
    }
  }

  scan(root);

  metrics.avgFileSize = allFiles.length
    ? allFiles.reduce((sum, f) => sum + f.size, 0) / allFiles.length
    : 0;
  metrics.largestFiles = allFiles.sort((a, b) => b.size - a.size).slice(0, 5);

  return { metrics, routeFiles };
}

/**
 * Test-file-to-source ratio. This is a structural signal, not measured line or
 * branch coverage, and must never be reported as coverage.
 */
function detectTestRatioGap(testFiles: number, tsFiles: number): KnowledgeEntry | null {
  const ratio = tsFiles > 0 ? testFiles / tsFiles : 0;
  const threshold = 0.5;

  if (ratio < threshold) {
    return {
      id: 'gap-synthesis-test-file-ratio',
      category: 'gap',
      source: 'synthesis',
      data: {
        type: 'test-file-ratio',
        ratio,
        threshold,
        deficit: threshold - ratio,
        measured: 'test file count / TypeScript file count',
        notMeasured: 'line or branch coverage; no coverage instrumentation is collected',
        recommendation: 'Raise the test-file ratio or collect measured coverage before claiming coverage'
      },
      confidence: 0.95,
      lastUpdated: new Date().toISOString(),
      tags: ['testing', 'coverage', 'gap'],
      evidence: [
        `${testFiles} test files for ${tsFiles} TypeScript files`,
        `Test-file ratio: ${(ratio * 100).toFixed(1)}%`
      ]
    };
  }

  return null;
}

/** Count route handlers that actually call the admin auth guard. */
function detectAPIConvention(routeFiles: string[]): KnowledgeEntry | null {
  if (routeFiles.length === 0) return null;

  const guarded = routeFiles.filter((file) => {
    try {
      return readFileSync(file, 'utf-8').includes('validateAdminAuth');
    } catch {
      return false;
    }
  });

  if (guarded.length === 0) return null;

  return {
    id: 'pattern-internal-api-auth',
    category: 'pattern',
    source: 'internal',
    data: {
      type: 'api-auth',
      apiRoutes: routeFiles.length,
      guardedRoutes: guarded.length,
      unguardedRoutes: routeFiles.length - guarded.length,
      coverage: guarded.length / routeFiles.length,
      pattern: 'validateAdminAuth',
      convention: `${guarded.length} of ${routeFiles.length} route handlers call validateAdminAuth()`
    },
    confidence: 0.9,
    lastUpdated: new Date().toISOString(),
    tags: ['api', 'auth', 'pattern', 'convention'],
    evidence: [`Scanned ${routeFiles.length} route.ts files`, `${guarded.length} call validateAdminAuth`]
  };
}

function detectWorkflowPattern(workflows: number): KnowledgeEntry | null {
  if (workflows === 0) return null;

  return {
    id: 'pattern-internal-ci-workflows',
    category: 'pattern',
    source: 'internal',
    data: {
      type: 'ci-workflows',
      count: workflows,
      description: `${workflows} GitHub Actions workflow files detected in .github/workflows`
    },
    confidence: 0.85,
    lastUpdated: new Date().toISOString(),
    tags: ['ci', 'workflows', 'pattern'],
    evidence: [`${workflows} workflow files detected`]
  };
}

async function detectPatterns(): Promise<void> {
  console.log('🔍 Running pattern detection...');

  const { metrics, routeFiles } = scanCodebase('.');
  console.log(`   - Scanned ${metrics.totalFiles} files`);
  console.log(`   - ${metrics.tsFiles} TypeScript files`);
  console.log(`   - ${metrics.testFiles} test files`);
  console.log(`   - ${metrics.apiRoutes} API routes`);
  console.log(`   - ${metrics.pages} pages`);
  console.log(`   - ${metrics.workflows} workflows`);

  // Add metrics entry with deterministic ID
  const metricsEntry: KnowledgeEntry = {
    id: 'metric-internal-codebase-metrics',
    category: 'metric',
    source: 'internal',
    data: {
      ...metrics,
      largestFiles: metrics.largestFiles.map(f => ({
        path: f.path.replace('./', ''),
        sizeKB: Math.round(f.size / 1024)
      })),
      avgFileSizeKB: Math.round(metrics.avgFileSize / 1024)
    },
    confidence: 0.98,
    lastUpdated: new Date().toISOString(),
    tags: ['codebase', 'metrics', 'structure'],
    evidence: [
      `${metrics.totalFiles} total files`,
      `${metrics.tsFiles} TypeScript files`,
      `${metrics.workflows} CI workflows`
    ]
  };

  knowledgeStore.add(metricsEntry);

  // Detect patterns
  const patterns = [
    detectTestRatioGap(metrics.testFiles, metrics.tsFiles),
    detectAPIConvention(routeFiles),
    detectWorkflowPattern(metrics.workflows)
  ].filter(Boolean) as KnowledgeEntry[];

  for (const pattern of patterns) {
    knowledgeStore.add(pattern);
    console.log(`   ✅ Detected: ${pattern.data.type || pattern.category}`);
  }

  const stats = knowledgeStore.getStats();
  console.log(`\n📊 Pattern Detection Complete:`);
  console.log(`   Total entries: ${stats.total}`);
  console.log(`   Patterns: ${stats.byCategory.pattern || 0}`);
  console.log(`   Gaps: ${stats.byCategory.gap || 0}`);
  if (stats.quarantinedCount > 0) {
    console.warn(`   ⚠️  Quarantined entries: ${stats.quarantinedCount} (run pnpm check:knowledge-store)`);
  }
}

if (require.main === module) {
  detectPatterns().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

export { detectPatterns, scanCodebase, detectAPIConvention, detectTestRatioGap, detectWorkflowPattern };

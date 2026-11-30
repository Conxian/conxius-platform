#!/usr/bin/env node
/**
 * Regenerates the admin dashboard's installer copy from the canonical source in
 * `packages/cli/src/installer.ts`.
 *
 * The dashboard cannot depend on the CLI package: its Dockerfile copies only
 * `services/admin-dashboard` into the builder stage, so a workspace dependency
 * would break the client's image build. Instead the dashboard keeps a generated
 * copy, and `--check` fails CI when that copy goes stale.
 *
 * Usage:
 *   node scripts/sync-installer-core.mjs           # rewrite the copy
 *   node scripts/sync-installer-core.mjs --check   # exit 1 if the copy is stale
 */

import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SOURCE = resolve(ROOT, 'packages/cli/src/installer.ts');
const TARGET = resolve(ROOT, 'services/admin-dashboard/src/lib/support/installer.ts');

const LOGGER_SHIM = `type InstallerLogger = { info: (message: string) => void };

let logger: InstallerLogger = { info: () => {} };

/** Hosts (the admin dashboard, the CLI) supply their own log sink. */
export function setInstallerLogger(next: InstallerLogger): void {
  logger = next;
}`;

const DASHBOARD_SHIM = `import { createLogger } from './logger';

const logger = createLogger('installer');`;

const GENERATED_HEADER = `/**
 * GENERATED FILE - do not edit directly.
 *
 * Canonical source: packages/cli/src/installer.ts
 * Regenerate with:  pnpm run sync:installer-core
 * CI fails when this copy is stale (check:installer-core-sync).
 *
 * The copy exists because the admin-dashboard Dockerfile builds from
 * services/admin-dashboard alone; a workspace dependency on @conxian/cli would
 * break the client image build.
 */`;

function render() {
  const canonical = readFileSync(SOURCE, 'utf8');
  if (!canonical.includes(LOGGER_SHIM)) {
    throw new Error(
      `Expected the canonical logger shim in ${SOURCE}. ` +
        `If the shim changed, update LOGGER_SHIM in this script as well.`
    );
  }
  // Drop the canonical module docblock and replace it with the generated notice.
  const withoutHeader = canonical.replace(/^\/\*\*[\s\S]*?\*\/\n/, '');
  return `${GENERATED_HEADER}\n${withoutHeader.replace(LOGGER_SHIM, DASHBOARD_SHIM)}`;
}

const checkOnly = process.argv.includes('--check');
const expected = render();

let current = '';
try {
  current = readFileSync(TARGET, 'utf8');
} catch {
  current = '';
}

if (checkOnly) {
  if (current !== expected) {
    console.error(
      'installer-core-sync: the admin dashboard installer copy is stale.\n' +
        'Run: pnpm run sync:installer-core\n' +
        `Canonical source: ${SOURCE}\n` +
        `Generated target: ${TARGET}`
    );
    process.exit(1);
  }
  console.log('installer-core-sync: PASS (dashboard copy matches packages/cli/src/installer.ts)');
  process.exit(0);
}

if (current === expected) {
  console.log('installer-core-sync: already up to date');
  process.exit(0);
}

writeFileSync(TARGET, expected, 'utf8');
console.log(`installer-core-sync: wrote ${TARGET}`);

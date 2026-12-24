#!/usr/bin/env node
/**
 * `@conxian/cli` — the single entry command for a client self-hosting a Conxian stack.
 *
 * Exit codes are part of the contract:
 *   0  the command succeeded
 *   1  a check failed (validation, pre-flight, or doctor)
 *   2  usage error (bad arguments)
 */

import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import {
  describeEnvironment,
  loadConfigFile,
  redactConfig,
  resolveConfig,
  writeConfigFile,
  DEFAULT_CONFIG_PATH,
} from './config.js';
import { classifyFailures, runDoctor, watchDoctor } from './doctor.js';
import { envFile, renderTarget } from './generators.js';
import type { DeploymentTarget, Environment, InstallerConfig } from './installer.js';
import {
  CLI_VERSION,
  generateDeploymentManifest,
  runPreFlightDiagnostics,
  setInstallerLogger,
  validateInstallerConfig,
} from './installer.js';

const VERSION = CLI_VERSION;

const USAGE = `@conxian/cli ${VERSION} — Conxian self-hosted installer and diagnostics

Usage: conxian <command> [options]

Commands:
  init        Write a client configuration file (mode 0600)
  validate    Check a configuration without touching the network
  env         Print the environment file the deployment targets reference
  generate    Render docker-compose, NixOS, Helm, or systemd artifacts
  preflight   Run the fail-closed connectivity diagnostics once
  doctor      Diagnose failures and print remediation steps (use --watch to poll)

Common options:
  --config <path>        Configuration file (default: ${DEFAULT_CONFIG_PATH})
  --json                 Machine-readable output
  --quiet                Suppress progress output
  -h, --help             Show this help
  -v, --version          Show the version

init options:
  --environment <env>    production | staging | development (default: production)
  --target <target>      Default target written into the configuration

env options:
  --write <path>         Write the environment file (mode 0600) instead of printing it

generate options:
  --target <target>      docker-compose | nixos | helm | systemd (required)
  --out <dir>            Output directory (default: .)
  --gateway-image <ref>  Pinned gateway image, e.g. ghcr.io/conxian/conxian-gateway:0.2.0
  --nexus-image <ref>    Pinned nexus image, e.g. ghcr.io/conxian/conxian-nexus:0.5.0
  --dashboard-image <ref> Pinned dashboard image (optional)

doctor options:
  --watch                Poll continuously instead of running once
  --interval <seconds>   Poll interval for --watch (default: 30)
  --max-polls <count>    Stop after this many polls

Exit codes: 0 success · 1 check failed · 2 usage error
`;

class UsageError extends Error {}

interface ParsedArgs {
  command: string;
  flags: Map<string, string | true>;
}

function parseArgs(argv: string[]): ParsedArgs {
  const [command, ...rest] = argv;
  if (!command) throw new UsageError('No command given.');
  const flags = new Map<string, string | true>();
  for (let index = 0; index < rest.length; index += 1) {
    const token = rest[index];
    if (token === undefined) break;
    if (!token.startsWith('-')) throw new UsageError(`Unexpected argument: ${token}`);
    const name = token.replace(/^--?/, '');
    const booleanFlags = new Set(['json', 'quiet', 'help', 'h', 'version', 'v', 'watch']);
    if (booleanFlags.has(name)) {
      flags.set(name, true);
      continue;
    }
    const value = rest[index + 1];
    if (value === undefined || value.startsWith('--')) {
      throw new UsageError(`Flag --${name} requires a value.`);
    }
    flags.set(name, value);
    index += 1;
  }
  return { command, flags };
}

function flagString(flags: Map<string, string | true>, name: string): string | undefined {
  const value = flags.get(name);
  if (value === undefined || value === true) return undefined;
  return value;
}

function flagBool(flags: Map<string, string | true>, ...names: string[]): boolean {
  return names.some((name) => flags.get(name) === true);
}

function emit(payload: unknown, asJson: boolean, text: () => string): void {
  process.stdout.write(asJson ? JSON.stringify(payload, null, 2) + '\n' : text());
}

const TARGETS: ReadonlyArray<DeploymentTarget> = ['docker-compose', 'nixos', 'helm', 'systemd'];

function requireTarget(value: string | undefined): DeploymentTarget {
  if (!value) throw new UsageError(`--target is required. One of: ${TARGETS.join(', ')}`);
  if (!(TARGETS as ReadonlyArray<string>).includes(value)) {
    throw new UsageError(`Unknown target ${JSON.stringify(value)}. One of: ${TARGETS.join(', ')}`);
  }
  return value as DeploymentTarget;
}

async function commandInit(flags: Map<string, string | true>): Promise<number> {
  const asJson = flagBool(flags, 'json');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const environment = describeEnvironment(flagString(flags, 'environment') ?? 'production');
  const target = requireTarget(flagString(flags, 'target') ?? 'docker-compose');

  const { config: seed } = resolveConfig({ path, overrides: {} });
  const candidate: Partial<InstallerConfig> = {
    ...seed,
    environment: seed.environment ?? environment,
    target: seed.target ?? target,
  };

  const validation = validateInstallerConfig(candidate);
  if (!validation.valid) {
    emit(
      { ok: false, path, errors: validation.errors, warnings: validation.warnings },
      asJson,
      () =>
        `Cannot write ${path}: the configuration is incomplete.\n` +
        validation.errors.map((error) => `  - ${error}`).join('\n') +
        '\n\nProvide the missing values as CONXIAN_* environment variables, then re-run init.\n' +
        'Run `conxian init --help` for the variable list.\n'
    );
    return 1;
  }

  writeConfigFile(path, candidate);
  emit({ ok: true, path, config: redactConfig(candidate), warnings: validation.warnings }, asJson, () => {
    const lines = [`Wrote ${path} (mode 0600).`, '', 'Values:'];
    for (const [key, value] of Object.entries(redactConfig(candidate))) lines.push(`  ${key}: ${value}`);
    if (validation.warnings.length > 0) {
      lines.push('', 'Warnings:');
      for (const warning of validation.warnings) lines.push(`  - ${warning}`);
    }
    lines.push('', 'Next: conxian preflight');
    return lines.join('\n') + '\n';
  });
  return 0;
}

function commandValidate(flags: Map<string, string | true>): number {
  const asJson = flagBool(flags, 'json');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const { config, source } = resolveConfig({ path });
  const validation = validateInstallerConfig(config);
  emit(
    { ok: validation.valid, source, errors: validation.errors, warnings: validation.warnings },
    asJson,
    () => {
      const lines = [`Configuration: ${validation.valid ? 'VALID' : 'INVALID'} (source: ${source})`];
      for (const error of validation.errors) lines.push(`  ERROR   ${error}`);
      for (const warning of validation.warnings) lines.push(`  WARNING ${warning}`);
      return lines.join('\n') + '\n';
    }
  );
  return validation.valid ? 0 : 1;
}

function commandEnv(flags: Map<string, string | true>): number {
  const asJson = flagBool(flags, 'json');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const writeTo = flagString(flags, 'write');
  const { config } = resolveConfig({ path });
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    emit({ ok: false, errors: validation.errors }, asJson, () =>
      'Configuration is invalid:\n' + validation.errors.map((e) => `  - ${e}`).join('\n') + '\n'
    );
    return 1;
  }
  const manifest = generateDeploymentManifest(config);
  const content = envFile(manifest);
  if (writeTo) {
    writeFileSync(resolve(writeTo), content, { encoding: 'utf8', mode: 0o600 });
    emit({ ok: true, written: writeTo }, asJson, () => `Wrote ${writeTo} (mode 0600).\n`);
    return 0;
  }
  process.stdout.write(content);
  return 0;
}

function commandGenerate(flags: Map<string, string | true>): number {
  const asJson = flagBool(flags, 'json');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const target = requireTarget(flagString(flags, 'target'));
  const outDir = flagString(flags, 'out') ?? '.';
  const gatewayImage = flagString(flags, 'gateway-image');
  const nexusImage = flagString(flags, 'nexus-image');
  const dashboardImage = flagString(flags, 'dashboard-image');

  const { config } = resolveConfig({ path });
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    emit({ ok: false, errors: validation.errors }, asJson, () =>
      'Cannot generate from an invalid configuration:\n' +
      validation.errors.map((e) => `  - ${e}`).join('\n') +
      '\n'
    );
    return 1;
  }

  const manifest = generateDeploymentManifest(config);
  let rendered: { filename: string; content: string };
  try {
    rendered = renderTarget(target, manifest, {
      gatewayImage: gatewayImage ?? '',
      nexusImage: nexusImage ?? '',
      dashboardImage,
    });
  } catch (error) {
    emit({ ok: false, error: (error as Error).message }, asJson, () => `${(error as Error).message}\n`);
    return 2;
  }

  const destination = resolve(outDir, rendered.filename);
  writeFileSync(destination, rendered.content, 'utf8');
  emit({ ok: true, target, written: destination }, asJson, () => `Wrote ${destination}\n`);
  return 0;
}

async function commandPreflight(flags: Map<string, string | true>): Promise<number> {
  const asJson = flagBool(flags, 'json');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const { config } = resolveConfig({ path });
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    emit({ ok: false, errors: validation.errors }, asJson, () =>
      'Configuration is invalid; pre-flight will not run.\n' +
      validation.errors.map((e) => `  - ${e}`).join('\n') +
      '\n'
    );
    return 1;
  }

  const report = await runPreFlightDiagnostics(config);
  emit(report, asJson, () => {
    const lines = ['Pre-flight diagnostics', ''];
    for (const component of report.components) {
      const mark = component.status === 'healthy' ? 'OK  ' : 'FAIL';
      lines.push(`  [${mark}] ${component.component.padEnd(12)} ${component.details}`);
    }
    lines.push('', `Score: ${report.overallScore}% — ${report.passed ? 'PASSED' : 'FAILED'}`);
    if (!report.passed) lines.push('Run `conxian doctor` for remediation steps.');
    return lines.join('\n') + '\n';
  });
  return report.passed ? 0 : 1;
}

async function commandDoctor(flags: Map<string, string | true>): Promise<number> {
  const asJson = flagBool(flags, 'json');
  const quiet = flagBool(flags, 'quiet');
  const path = flagString(flags, 'config') ?? DEFAULT_CONFIG_PATH;
  const { config } = resolveConfig({ path });
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    emit({ ok: false, errors: validation.errors }, asJson, () =>
      'Configuration is invalid; doctor will not run.\n' +
      validation.errors.map((e) => `  - ${e}`).join('\n') +
      '\n'
    );
    return 1;
  }

  const renderReport = (report: Awaited<ReturnType<typeof runDoctor>>): string => {
    const lines: string[] = [];
    if (report.passed) {
      lines.push(`All ${report.diagnostics.components.length} components healthy at ${report.checkedAtIso}.`);
      return lines.join('\n');
    }
    lines.push(`Doctor found ${report.remediations.length} failing component(s) at ${report.checkedAtIso}.`, '');
    for (const remediation of report.remediations) {
      lines.push(`  ${remediation.component} [${remediation.failureClass}]`);
      lines.push(`    Observed: ${remediation.observation}`);
      for (const step of remediation.steps) lines.push(`    -> ${step}`);
      lines.push('');
    }
    if (report.remediations.every((r) => !r.automated)) {
      lines.push('None of these failures can be fixed automatically; each step above is yours to run.');
    }
    return lines.join('\n');
  };

  if (flagBool(flags, 'watch')) {
    const intervalSeconds = Number(flagString(flags, 'interval') ?? '30');
    const maxPolls = Number(flagString(flags, 'max-polls') ?? '0') || Number.POSITIVE_INFINITY;
    const reports = await watchDoctor(config, {
      intervalMs: intervalSeconds * 1000,
      maxPolls,
      onPoll: (report) => {
        if (quiet || asJson) return;
        if (report.changed) process.stdout.write(renderReport(report) + '\n');
      },
    });
    const latest = reports[reports.length - 1];
    if (asJson) process.stdout.write(JSON.stringify(reports, null, 2) + '\n');
    if (!latest) throw new Error('doctor --watch produced no reports');
    return latest.passed ? 0 : 1;
  }

  const report = await runDoctor(config);
  emit(report, asJson, () => renderReport(report) + '\n');
  return report.passed ? 0 : 1;
}

export async function main(argv: string[] = process.argv.slice(2)): Promise<number> {
  // `conxian --version` has no command, so these are handled before parsing.
  if (argv.length === 1 && (argv[0] === '--version' || argv[0] === '-v')) {
    process.stdout.write(`${VERSION}\n`);
    return 0;
  }
  if (argv.length === 1 && (argv[0] === '--help' || argv[0] === '-h')) {
    process.stdout.write(USAGE);
    return 0;
  }

  let parsed: ParsedArgs;
  try {
    parsed = parseArgs(argv);
  } catch (error) {
    process.stderr.write(`${(error as Error).message}\n\n${USAGE}`);
    return 2;
  }

  if (flagBool(parsed.flags, 'help', 'h')) {
    process.stdout.write(USAGE);
    return 0;
  }
  if (flagBool(parsed.flags, 'version', 'v')) {
    process.stdout.write(`${VERSION}\n`);
    return 0;
  }
  if (flagBool(parsed.flags, 'quiet') === false) {
    setInstallerLogger({ info: () => {} });
  }

  try {
    switch (parsed.command) {
      case 'init':
        return await commandInit(parsed.flags);
      case 'validate':
        return commandValidate(parsed.flags);
      case 'env':
        return commandEnv(parsed.flags);
      case 'generate':
        return commandGenerate(parsed.flags);
      case 'preflight':
        return await commandPreflight(parsed.flags);
      case 'doctor':
        return await commandDoctor(parsed.flags);
      case 'help':
        process.stdout.write(USAGE);
        return 0;
      default:
        throw new UsageError(`Unknown command: ${parsed.command}`);
    }
  } catch (error) {
    if (error instanceof UsageError) {
      process.stderr.write(`${error.message}\n\n${USAGE}`);
      return 2;
    }
    process.stderr.write(`conxian: ${(error as Error).message}\n`);
    return 1;
  }
}

const invokedDirectly =
  process.argv[1] !== undefined && /(?:^|\/)(?:cli|conxian)(?:\.js|\.ts)?$/.test(process.argv[1]);

if (invokedDirectly) {
  void main().then((code) => {
    process.exitCode = code;
  });
}

export { USAGE, VERSION, loadConfigFile, classifyFailures };

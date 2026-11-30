import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import { mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  DEFAULT_CONFIG_PATH,
  SECRET_KEYS,
  configFromEnv,
  redactConfig,
  resolveConfig,
  writeConfigFile,
} from '../src/config';
import { classifyFailures, runDoctor, watchDoctor } from '../src/doctor';
import { envFile, renderTarget } from '../src/generators';
import type { InstallerConfig, PreFlightDiagnosticReport } from '../src/installer';
import { generateDeploymentManifest, runPreFlightDiagnostics, validateInstallerConfig } from '../src/installer';
import { main } from '../src/cli';

const validConfig: InstallerConfig = {
  environment: 'production',
  coreDbUri: 'postgresql://user:pass@127.0.0.1:1/conxian',
  bitcoinRpcUrl: 'https://btc.example.com',
  stacksRpcUrl: 'https://stacks.example.com',
  m2mToken: 'cx_live_abcdefghijklmnop',
  gatewayAdminKey: 'a'.repeat(32),
  gatewayJwtSecret: 'b'.repeat(48),
  gatewayBaseUrl: 'https://gateway.example.com',
  nexusBaseUrl: 'https://nexus.example.com',
  redisUrl: 'redis://redis.example.com:6379',
  target: 'docker-compose',
};

describe('configuration', () => {
  let dir: string;
  beforeEach(() => {
    dir = mkdtempSync(join(tmpdir(), 'conxian-cli-'));
  });
  afterEach(() => {
    rmSync(dir, { recursive: true, force: true });
  });

  it('writes the config file owner-only', () => {
    const path = join(dir, 'conxian.json');
    writeConfigFile(path, validConfig);
    const mode = statSync(path).mode & 0o777;
    expect(mode).toBe(0o600);
  });

  it('refuses to write an invalid configuration', () => {
    const path = join(dir, 'conxian.json');
    expect(() => writeConfigFile(path, { ...validConfig, m2mToken: 'nope' })).toThrow(/invalid/i);
  });

  it('redacts every secret key', () => {
    const redacted = redactConfig(validConfig);
    for (const key of SECRET_KEYS) {
      const value = redacted[key];
      if (value === undefined) continue;
      expect(value).toMatch(/redacted/);
      expect(value).not.toContain(validConfig[key] as string);
    }
    expect(redacted.coreDbUri).toBe(validConfig.coreDbUri);
  });

  it('binds CONXIAN_* environment variables', () => {
    const config = configFromEnv({
      CONXIAN_ENVIRONMENT: 'staging',
      CONXIAN_M2M_TOKEN: 'cx_test_abc',
      CONXIAN_TARGET: 'helm',
      UNRELATED: 'ignored',
    } as NodeJS.ProcessEnv);
    expect(config.environment).toBe('staging');
    expect(config.m2mToken).toBe('cx_test_abc');
    expect(config.target).toBe('helm');
    expect(config).not.toHaveProperty('UNRELATED');
  });

  it('lets environment override file per key, not wholesale', () => {
    const path = join(dir, 'conxian.json');
    writeFileSync(path, JSON.stringify(validConfig));
    const resolved = resolveConfig({
      path,
      env: { CONXIAN_M2M_TOKEN: 'cx_test_override' } as NodeJS.ProcessEnv,
    });
    expect(resolved.config.m2mToken).toBe('cx_test_override');
    expect(resolved.config.coreDbUri).toBe(validConfig.coreDbUri);
  });

  it('fails closed on a missing config file', () => {
    expect(() => resolveConfig({ path: join(dir, 'absent.json') }).config).not.toThrow();
    // Absent file yields environment-only config, which then fails validation.
    const resolved = resolveConfig({ path: join(dir, 'absent.json'), env: {} as NodeJS.ProcessEnv });
    expect(validateInstallerConfig(resolved.config).valid).toBe(false);
  });
});

describe('deployment generators', () => {
  const manifest = generateDeploymentManifest(validConfig, { generateSecret: () => 'c'.repeat(64) });

  it('rejects an unpinned image instead of guessing one', () => {
    expect(() =>
      renderTarget('docker-compose', manifest as never, { gatewayImage: 'ghcr.io/conxian/gw', nexusImage: 'ghcr.io/conxian/nx:1.0.0' })
    ).toThrow(/pinned to an explicit tag/);
  });

  it('rejects a mutable :latest tag', () => {
    expect(() =>
      renderTarget('docker-compose', manifest as never, {
        gatewayImage: 'ghcr.io/conxian/gw:latest',
        nexusImage: 'ghcr.io/conxian/nx:1.0.0',
      })
    ).toThrow(/must not use the mutable :latest tag/);
  });

  it('renders a compose file with a real nexus service and no inlined secrets', () => {
    const { filename, content } = renderTarget('docker-compose', manifest as never, {
      gatewayImage: 'ghcr.io/conxian/conxian-gateway:0.1.5',
      nexusImage: 'ghcr.io/conxian/conxian-nexus:0.4.23',
    });
    expect(filename).toBe('docker-compose.production.yml');
    expect(content).toMatch(/nexus:/);
    expect(content).toContain('ghcr.io/conxian/conxian-gateway:0.1.5');
    expect(content).toContain('ghcr.io/conxian/conxian-nexus:0.4.23');
    // Secrets are references, never literals.
    expect(content).toContain('${JWT_SECRET}');
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
    expect(content).not.toContain(validConfig.m2mToken);
    expect(content).not.toMatch(/nginx:1\.27-alpine/);
  });

  it('renders a NixOS module that runs pre-flight before the units start', () => {
    const { filename, content } = renderTarget('nixos', manifest as never, {
      gatewayImage: 'ghcr.io/conxian/conxian-gateway:0.1.5',
      nexusImage: 'ghcr.io/conxian/conxian-nexus:0.4.23',
    });
    expect(filename).toBe('conxian.nix');
    expect(content).toContain('systemd.services.conxian-preflight');
    expect(content).toContain('before = [ "podman-conxian-gateway.service" ]');
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
  });

  it('renders Helm values with empty secrets bound to an existing Secret', () => {
    const { filename, content } = renderTarget('helm', manifest as never, {
      gatewayImage: 'ghcr.io/conxian/conxian-gateway:0.1.5',
      nexusImage: 'ghcr.io/conxian/conxian-nexus:0.4.23',
    });
    expect(filename).toBe('values.yaml');
    expect(content).toContain('existingSecret: conxian-secrets');
    expect(content).toContain('repository: ghcr.io/conxian/conxian-gateway');
    expect(content).toContain('tag: "0.1.5"');
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
  });

  it('emits an env file that carries the generated gateway secrets', () => {
    const content = envFile(manifest as never);
    expect(content).toContain('JWT_SECRET=');
    expect(content).toContain('M2M_TOKEN=cx_live_abcdefghijklmnop');
    expect(content).toMatch(/keep it out of version control/i);
  });
});

describe('doctor remediation', () => {
  const report = (
    components: PreFlightDiagnosticReport['components']
  ): PreFlightDiagnosticReport => ({
    passed: components.every((c) => c.status === 'healthy'),
    overallScore: 0,
    components,
    timestampIso: '2026-11-30T00:00:00.000Z',
  });

  it('classifies Nexus safety mode from the observed detail', () => {
    const remediations = classifyFailures(
      report([
        { component: 'nexus', status: 'unreachable', latencyMs: 1, details: 'nexus reports safety-mode: chain view behind' },
      ])
    );
    expect(remediations[0]?.failureClass).toBe('nexus-safety-mode');
    expect(remediations[0]?.steps.join(' ')).toMatch(/fully synced/i);
  });

  it('classifies DNS failures', () => {
    const remediations = classifyFailures(
      report([
        { component: 'gateway', status: 'unreachable', latencyMs: 1, details: 'getaddrinfo ENOTFOUND gateway.internal' },
      ])
    );
    expect(remediations[0]?.failureClass).toBe('dns-drift');
  });

  it('classifies cache failures as ephemeral-cache and points at persistence', () => {
    const remediations = classifyFailures(
      report([{ component: 'cache', status: 'unreachable', latencyMs: 1, details: 'connection refused' }])
    );
    expect(remediations[0]?.failureClass).toBe('ephemeral-cache');
    expect(remediations[0]?.steps.join(' ')).toMatch(/append-only/i);
  });

  it('never claims a remediation is automated', () => {
    const remediations = classifyFailures(
      report([{ component: 'gateway', status: 'unreachable', latencyMs: 1, details: 'boom' }])
    );
    expect(remediations.every((r) => r.automated === false)).toBe(true);
  });

  it('reports no remediation when everything is healthy', () => {
    expect(
      classifyFailures(
        report([{ component: 'gateway', status: 'healthy', latencyMs: 1, details: 'ok' }])
      )
    ).toEqual([]);
  });

  it('marks a watch poll as changed only on a state transition', async () => {
    // Status is driven by an explicit flag rather than a call counter, because
    // several components share one fetch and would advance a counter unevenly.
    let healthy = false;
    const fetchImpl = (async () =>
      new Response('{}', { status: healthy ? 200 : 500 })) as unknown as typeof fetch;

    let polls = 0;
    const reports = await watchDoctor(
      {
        ...validConfig,
        gatewayBaseUrl: 'https://gw.test',
        nexusBaseUrl: 'https://nexus.test',
        bitcoinRpcUrl: 'https://btc.test',
        stacksRpcUrl: 'https://stacks.test',
        redisUrl: undefined,
        enclaveKmsUrl: undefined,
      },
      {
        fetchImpl,
        maxPolls: 3,
        sleep: async () => {},
        onPoll: () => {
          polls += 1;
          // Recover after the first poll, then hold steady.
          if (polls === 1) healthy = true;
        },
      }
    );
    expect(reports).toHaveLength(3);
    expect(reports[0]?.changed).toBe(true);
    expect(reports[1]?.changed).toBe(true);
    expect(reports[2]?.changed).toBe(false);
  });
});

describe('cli exit codes', () => {
  let dir: string;
  let originalCwd: string;
  // The commands read ambient CONXIAN_* variables, so a developer with them set in
  // their shell would see false failures. Scrub them for the duration of each test.
  let savedEnv: Record<string, string>;

  beforeEach(() => {
    savedEnv = {};
    for (const key of Object.keys(process.env)) {
      if (key.startsWith('CONXIAN_')) {
        savedEnv[key] = process.env[key] as string;
        delete process.env[key];
      }
    }
    dir = mkdtempSync(join(tmpdir(), 'conxian-cli-run-'));
    originalCwd = process.cwd();
    process.chdir(dir);
  });

  afterEach(() => {
    process.chdir(originalCwd);
    for (const [key, value] of Object.entries(savedEnv)) process.env[key] = value;
    rmSync(dir, { recursive: true, force: true });
  });

  it('returns 2 for a usage error', async () => {
    await expect(main(['generate'])).resolves.toBe(2);
    await expect(main(['nonsense'])).resolves.toBe(2);
    await expect(main([])).resolves.toBe(2);
  });

  it('returns 0 for --version and --help', async () => {
    await expect(main(['--version'])).resolves.toBe(0);
    await expect(main(['--help'])).resolves.toBe(0);
  });

  it('returns 1 for validate with no configuration', async () => {
    await expect(main(['validate'])).resolves.toBe(1);
  });


  it('ignores ambient CONXIAN_* variables once scrubbed', async () => {
    process.env.CONXIAN_CORE_DB_URI = 'postgresql://u:p@127.0.0.1:1/db';
    delete process.env.CONXIAN_CORE_DB_URI;
    await expect(main(['validate'])).resolves.toBe(1);
  });

  it('returns 0 for validate with a written configuration', async () => {
    writeConfigFile(DEFAULT_CONFIG_PATH, validConfig);
    await expect(main(['validate'])).resolves.toBe(0);
  });

  it('returns 2 when generate is asked for an unpinned image', async () => {
    writeConfigFile(DEFAULT_CONFIG_PATH, validConfig);
    await expect(main(['generate', '--target', 'docker-compose'])).resolves.toBe(2);
  });

  it('writes a pinned compose artifact and returns 0', async () => {
    writeConfigFile(DEFAULT_CONFIG_PATH, validConfig);
    const code = await main([
      'generate',
      '--target',
      'docker-compose',
      '--gateway-image',
      'ghcr.io/conxian/conxian-gateway:0.1.5',
      '--nexus-image',
      'ghcr.io/conxian/conxian-nexus:0.4.23',
    ]);
    expect(code).toBe(0);
    const written = readFileSync(join(dir, 'docker-compose.production.yml'), 'utf8');
    expect(written).toContain('conxian-gateway:0.1.5');
  });

  it('refuses to write a config that fails validation', async () => {
    await expect(main(['init'])).resolves.toBe(1);
  });
});

describe('runPreFlightDiagnostics', () => {
  const healthyFetch = (async (input: string | URL | Request) => {
    const url = String(input);
    if (url.includes('btc.example.com')) {
      return new Response(JSON.stringify({ jsonrpc: '1.0', id: 'preflight', result: 800000 }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    }
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  }) as typeof fetch;

  it('reports a missing M2M token as unauthorized instead of throwing', async () => {
    const { m2mToken: _omitted, ...withoutToken } = validConfig;
    const report = await runPreFlightDiagnostics(withoutToken as InstallerConfig, healthyFetch);
    const token = report.components.find((c) => c.component === 'm2m-token');
    expect(token?.status).toBe('unauthorized');
    expect(report.passed).toBe(false);
  });

  it('probes all eight components and scores them', async () => {
    const report = await runPreFlightDiagnostics(validConfig, healthyFetch);
    expect(report.components).toHaveLength(8);
    expect(report.overallScore).toBeGreaterThanOrEqual(0);
    expect(report.overallScore).toBeLessThanOrEqual(100);
  });

  it('never reports a dead gateway as healthy', async () => {
    const failingFetch = (async (input: string | URL | Request) => {
      if (String(input).includes('gateway.example.com')) {
        return new Response('nope', { status: 503 });
      }
      return healthyFetch(input);
    }) as typeof fetch;
    const report = await runPreFlightDiagnostics(validConfig, failingFetch);
    expect(report.components.find((c) => c.component === 'gateway')?.status).toBe('unreachable');
  });
});

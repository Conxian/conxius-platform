import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import { mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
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
import type { DeploymentManifest, InstallerConfig, PreFlightDiagnosticReport } from '../src/installer';
import {
  CLI_VERSION,
  GATEWAY_CONDITIONAL_SECRET_KEYS,
  GATEWAY_HEALTH_PATH,
  GATEWAY_PERSISTENCE_MODE,
  GATEWAY_STATE_PATH,
  GATEWAY_UNCONDITIONAL_SECRET_KEYS,
  NEXUS_HEALTH_PATH,
  billingReferenceAgeHours,
  generateDeploymentManifest,
  parseUsdPerBtcCents,
  runPreFlightDiagnostics,
  validateInstallerConfig,
} from '../src/installer';
import { main } from '../src/cli';

const validConfig: InstallerConfig = {
  environment: 'production',
  coreDbUri: 'postgresql://user:pass@127.0.0.1:1/conxian',
  bitcoinRpcUrl: 'https://btc.example.com',
  stacksRpcUrl: 'https://stacks.example.com',
  m2mToken: 'cx_live_abcdefghijklmnop',
  gatewayJwtSecret: 'b'.repeat(48),
  gatewayBaseUrl: 'https://gateway.example.com',
  nexusBaseUrl: 'https://nexus.example.com',
  redisUrl: 'redis://redis.example.com:6379',
  target: 'docker-compose',
  billingPricingMode: 'sats',
};

const pinnedImages = {
  gatewayImage: 'ghcr.io/conxian/conxian-gateway:0.2.0',
  nexusImage: 'ghcr.io/conxian/conxian-nexus:0.5.0',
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

  it('parses the feature flags that make a gateway secret mandatory', () => {
    const config = configFromEnv({
      CONXIAN_FIAT_PROVIDERS_ENABLED: 'true',
      CONXIAN_INFOBIP_ENABLED: '0',
    } as NodeJS.ProcessEnv);
    expect(config.fiatProvidersEnabled).toBe(true);
    expect(config.infobipEnabled).toBe(false);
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

describe('gateway secret contract', () => {
  it('separates the secrets the gateway always needs from the provider-gated ones', () => {
    expect([...GATEWAY_UNCONDITIONAL_SECRET_KEYS]).toEqual([
      'SETTLEMENT_INGRESS_SECRET',
      'OFFLINE_QUEUE_SECRET',
    ]);
    expect([...GATEWAY_CONDITIONAL_SECRET_KEYS]).toEqual(['FIAT_WEBHOOK_SECRET', 'HMAC_SECRET']);
  });

  it('does not require a provider secret while that provider is off', () => {
    expect(validateInstallerConfig(validConfig).valid).toBe(true);
  });

  it('requires FIAT_WEBHOOK_SECRET once a fiat provider is active', () => {
    const result = validateInstallerConfig({ ...validConfig, fiatProvidersEnabled: true });
    expect(result.valid).toBe(false);
    expect(result.errors.join(' ')).toMatch(/FIAT_WEBHOOK_SECRET/);
  });

  it('requires HMAC_SECRET once Infobip is active', () => {
    const result = validateInstallerConfig({ ...validConfig, infobipEnabled: true });
    expect(result.valid).toBe(false);
    expect(result.errors.join(' ')).toMatch(/HMAC_SECRET/);
  });

  it('refuses a stack with no billing pricing decision', () => {
    const { billingPricingMode: _omitted, ...rest } = validConfig;
    const result = validateInstallerConfig(rest as InstallerConfig);
    expect(result.valid).toBe(false);
    expect(result.errors.join(' ')).toMatch(/billing pricing decision/i);
    // The error must name both escapes, or the operator is stuck.
    expect(result.errors.join(' ')).toMatch(/sats/);
    expect(result.errors.join(' ')).toMatch(/billingBtcUsdReference/);
  });

  it('prices every plan in sats without a rate when billingPricingMode is sats', () => {
    const result = validateInstallerConfig({ ...validConfig, billingPricingMode: 'sats' });
    expect(result.valid).toBe(true);
    const env = envFile(generateDeploymentManifest({ ...validConfig, billingPricingMode: 'sats' }));
    expect(env).toContain('BILLING_PRICING_MODE=sats');
    expect(env).not.toContain('BILLING_BTC_USD_REFERENCE=');
  });

  it('emits a dated USD reference when the mode is usd', () => {
    const config: InstallerConfig = {
      ...validConfig,
      billingPricingMode: 'usd',
      billingBtcUsdReference: '$96,450.00',
      billingBtcUsdReferenceAsOf: new Date().toISOString().slice(0, 10),
    };
    expect(validateInstallerConfig(config).valid).toBe(true);
    const manifest = generateDeploymentManifest(config);
    const env = envFile(manifest);
    expect(env).toContain('BILLING_BTC_USD_REFERENCE=$96,450.00');
    expect(env).toContain(`BILLING_BTC_USD_REFERENCE_AS_OF=${config.billingBtcUsdReferenceAsOf}`);
    expect(env).not.toContain('BILLING_PRICING_MODE=sats');
    // Compose must pass the env-file values through, not embed the rate in the file.
    const compose = renderTarget('docker-compose', manifest, pinnedImages).content;
    expect(compose).toContain('BILLING_BTC_USD_REFERENCE=${BILLING_BTC_USD_REFERENCE}');
    expect(compose).toContain('BILLING_BTC_USD_REFERENCE_AS_OF=${BILLING_BTC_USD_REFERENCE_AS_OF}');
  });

  it('infers usd mode from a supplied reference', () => {
    const { billingPricingMode: _omitted, ...rest } = validConfig;
    const result = validateInstallerConfig({
      ...rest,
      billingBtcUsdReference: '96450',
    } as InstallerConfig);
    expect(result.valid).toBe(true);
  });

  it('rejects a reference the gateway would refuse to quote with', () => {
    const { billingPricingMode: _mode, ...usdBase } = validConfig;
    const stale = { ...usdBase, billingBtcUsdReference: '96450', billingBtcUsdReferenceAsOf: '2026-01-01' };
    const staleResult = validateInstallerConfig(stale);
    expect(staleResult.valid).toBe(false);
    expect(staleResult.errors.join(' ')).toMatch(/Stale billingBtcUsdReferenceAsOf/);

    for (const bad of ['', 'abc', '0', '-5']) {
      const result = validateInstallerConfig({ ...usdBase, billingBtcUsdReference: bad } as InstallerConfig);
      expect(result.valid, `reference ${JSON.stringify(bad)} must be rejected`).toBe(false);
    }
    const badDate = { ...usdBase, billingBtcUsdReference: '96450', billingBtcUsdReferenceAsOf: '24-12-2026' };
    expect(validateInstallerConfig(badDate).errors.join(' ')).toMatch(/YYYY-MM-DD/);
  });

  it('warns that an undated reference has uncheckable freshness', () => {
    const { billingPricingMode: _mode, ...usdBase } = validConfig;
    const result = validateInstallerConfig({ ...usdBase, billingBtcUsdReference: '96450' } as InstallerConfig);
    expect(result.valid).toBe(true);
    expect(result.warnings.join(' ')).toMatch(/freshness/i);
  });

  it('warns that a reference is ignored in sats mode', () => {
    const result = validateInstallerConfig({
      ...validConfig,
      billingPricingMode: 'sats',
      billingBtcUsdReference: '96450',
    });
    expect(result.valid).toBe(true);
    expect(result.warnings.join(' ')).toMatch(/ignored when billingPricingMode is sats/);
  });

  it('parses a USD-per-BTC rate the way the gateway does', () => {
    expect(parseUsdPerBtcCents('96450')).toBe(9_645_000);
    expect(parseUsdPerBtcCents('$96,450.00')).toBe(9_645_000);
    expect(parseUsdPerBtcCents(' 96450.5 ')).toBe(9_645_050);
    expect(parseUsdPerBtcCents('0')).toBeNull();
    expect(parseUsdPerBtcCents('')).toBeNull();
    expect(parseUsdPerBtcCents('abc')).toBeNull();
    const now = new Date('2026-12-24T12:00:00Z');
    expect(billingReferenceAgeHours('2026-12-24', now)).toBe(12);
    expect(billingReferenceAgeHours('2026-12-24T00:00:00Z', now)).toBeNull();
  });

  it('warns when no gateway endpoint is configured, because preflight then skips it', () => {
    const { gatewayBaseUrl: _omitted, ...rest } = validConfig;
    const result = validateInstallerConfig(rest as InstallerConfig);
    expect(result.valid).toBe(true);
    expect(result.warnings.join(' ')).toMatch(/gatewayBaseUrl/);
  });

  it('refuses a settlement secret equal to the fiat webhook secret', () => {
    const shared = 'c'.repeat(48);
    const result = validateInstallerConfig({
      ...validConfig,
      gatewaySettlementIngressSecret: shared,
      gatewayFiatWebhookSecret: shared,
    });
    expect(result.valid).toBe(false);
    expect(result.errors.join(' ')).toMatch(/must differ/);
  });

  it('rejects a short supplied gateway secret', () => {
    const result = validateInstallerConfig({ ...validConfig, gatewayOfflineQueueSecret: 'short' });
    expect(result.valid).toBe(false);
    expect(result.errors.join(' ')).toMatch(/OFFLINE_QUEUE_SECRET/);
  });

  it('generates distinct secrets so the gateway cannot refuse to start', () => {
    let counter = 0;
    const manifest = generateDeploymentManifest(validConfig, {
      generateSecret: () => `${(counter += 1).toString().padStart(4, '0')}${'d'.repeat(60)}`,
    });
    const values = Object.values(manifest.services.gateway.env);
    expect(values).toHaveLength(4);
    expect(new Set(values).size).toBe(values.length);
  });
});

describe('deployment generators', () => {
  const manifest = generateDeploymentManifest(validConfig, { generateSecret: () => 'c'.repeat(64) });

  it('rejects an unpinned image instead of guessing one', () => {
    expect(() =>
      renderTarget('docker-compose', manifest, { ...pinnedImages, gatewayImage: 'ghcr.io/conxian/gw' })
    ).toThrow(/pinned to an explicit tag/);
  });

  it('rejects a mutable :latest tag', () => {
    expect(() =>
      renderTarget('docker-compose', manifest, { ...pinnedImages, gatewayImage: 'ghcr.io/conxian/gw:latest' })
    ).toThrow(/must not use the mutable :latest tag/);
  });

  it('renders a compose file with the ports, env names and health paths the images use', () => {
    const { filename, content } = renderTarget('docker-compose', manifest, pinnedImages);
    expect(filename).toBe('docker-compose.production.yml');

    // Gateway: API_PORT 3000, health under /api/v1, durable state on a volume.
    expect(content).toContain('API_PORT=3000');
    expect(content).toContain('API_TOKEN=${API_TOKEN}');
    expect(content).toContain('M2M_GATEWAY_AUTH_MODE=${M2M_GATEWAY_AUTH_MODE:-legacy}');
    expect(content).toContain(`GATEWAY_STATE_PATH=${GATEWAY_STATE_PATH}`);
    expect(content).toContain(`GATEWAY_PERSISTENCE_MODE=${GATEWAY_PERSISTENCE_MODE}`);
    // The gateway prefers DATABASE_URL since conxian-gateway#1629; the legacy name is still honoured.
    expect(content).toContain('DATABASE_URL=${DATABASE_URL}');
    expect(content).toContain('MOR_WEBHOOK_DATABASE_URL=${MOR_WEBHOOK_DATABASE_URL}');

    // Both names must carry the same durable store, or one silently selects the in-memory backend.
    const env = envFile(manifest);
    const durable = env.split('\n').filter((l) => l.startsWith('DATABASE_URL='));
    const legacy = env.split('\n').filter((l) => l.startsWith('MOR_WEBHOOK_DATABASE_URL='));
    expect(durable).toHaveLength(1);
    expect(legacy).toHaveLength(1);
    const durableUri = durable[0]?.slice('DATABASE_URL='.length);
    const legacyUri = legacy[0]?.slice('MOR_WEBHOOK_DATABASE_URL='.length);
    expect(durableUri).toBeTruthy();
    expect(durableUri).toBe(legacyUri);
    expect(content).toContain(`http://localhost:3000${GATEWAY_HEALTH_PATH}`);
    expect(content).toContain('gateway_state:/usr/app');

    // Nexus reads STACKS_NODE_RPC_URL and must be told to bind cleartext.
    expect(content).toContain('STACKS_NODE_RPC_URL=${STACKS_RPC_URL}');
    expect(content).toContain('NEXUS_ALLOW_CLEARTEXT_BIND=1');
    expect(content).toContain(`http://localhost:3000${NEXUS_HEALTH_PATH}`);
    expect(content).toContain('DATABASE_URL=${CORE_DB_URI}');
    expect(content).toContain('REDIS_URL=${REDIS_URL}');

    // No placeholder service and no invented variables.
    expect(content).not.toMatch(/nginx:1\.27-alpine/);
    expect(content).not.toMatch(/^\s+- JWT_SECRET=/m);
    expect(content).not.toMatch(/^\s+- M2M_TOKEN=/m);
    expect(content).not.toMatch(/^\s+- PERSISTENCE_MODE=/m);
    expect(content).not.toMatch(/ADMIN_API_KEY=/);
    expect(content).not.toMatch(/KWIL_URL=/);

    // Secrets are references, never literals.
    expect(content).toContain('${SETTLEMENT_INGRESS_SECRET}');
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
    expect(content).not.toContain(validConfig.m2mToken);
  });

  it('omits the Kwil variables when no Kwil provider is configured', () => {
    const { content } = renderTarget('docker-compose', manifest, pinnedImages);
    expect(content).not.toContain('KWIL_PROVIDER_URL');
  });

  it('emits the Kwil variables when a provider is configured', () => {
    const withKwil = generateDeploymentManifest(
      { ...validConfig, kwilDbUrl: 'https://kwil.example.com', kwilDbId: 'conxian_index' },
      { generateSecret: () => 'c'.repeat(64) }
    );
    const { content } = renderTarget('docker-compose', withKwil, pinnedImages);
    expect(content).toContain('KWIL_PROVIDER_URL=${KWIL_PROVIDER_URL}');
    expect(content).toContain('KWIL_DB_ID=${KWIL_DB_ID}');
  });

  it('renders a dashboard service on its own port when an image is supplied', () => {
    const { content } = renderTarget('docker-compose', manifest, {
      ...pinnedImages,
      dashboardImage: 'ghcr.io/conxian/admin-dashboard:0.3.0',
    });
    expect(content).toContain('CORE_API_URL=http://gateway:3000');
    expect(content).toContain('ADMIN_DASHBOARD_API_KEY=${ADMIN_DASHBOARD_API_KEY}');
    expect(content).toContain(':3001');
  });

  it('renders a NixOS module that runs pre-flight before the units start', () => {
    const { filename, content } = renderTarget('nixos', manifest, pinnedImages);
    expect(filename).toBe('conxian.nix');
    expect(content).toContain('systemd.services.conxian-preflight');
    expect(content).toContain('before = [ "podman-conxian-gateway.service" ]');
    expect(content).toContain(`GATEWAY_PERSISTENCE_MODE = "${GATEWAY_PERSISTENCE_MODE}"`);
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
  });

  it('leaves no unresolved Nix interpolation for a gateway secret', () => {
    // `${SETTLEMENT_INGRESS_SECRET}` in a Nix file is an interpolation of a variable
    // that does not exist, so the module would not evaluate. Secrets travel in the
    // environment file instead.
    const { content } = renderTarget('nixos', manifest, pinnedImages);
    expect(content).not.toMatch(/\$\{[A-Z_]{3,}\}/);
    expect(content).toContain('options.conxian');
    expect(content).toContain('environmentFiles = [ envFile ]');
  });

  it('renders Helm values with empty secrets bound to an existing Secret', () => {
    const { filename, content } = renderTarget('helm', manifest, pinnedImages);
    expect(filename).toBe('values.yaml');
    expect(content).toContain('existingSecret: conxian-secrets');
    expect(content).toContain('repository: ghcr.io/conxian/conxian-gateway');
    expect(content).toContain('tag: "0.2.0"');
    expect(content).toContain(`healthPath: ${GATEWAY_HEALTH_PATH}`);
    expect(content).toContain(`healthPath: ${NEXUS_HEALTH_PATH}`);
    expect(content).not.toContain(validConfig.gatewayJwtSecret);
  });

  it('emits an env file that carries the generated gateway secrets', () => {
    const content = envFile(manifest);
    expect(content).toContain('API_TOKEN=cx_live_abcdefghijklmnop');
    expect(content).toContain('GATEWAY_JWT_SECRET=');
    expect(content).toContain('M2M_GATEWAY_AUTH_MODE=legacy');
    expect(content).toContain('SETTLEMENT_INGRESS_SECRET=');
    expect(content).toContain('OFFLINE_QUEUE_SECRET=');
    expect(content).toContain('ADMIN_DASHBOARD_API_KEY=');
    expect(content).toContain('POSTGRES_PASSWORD=');
    expect(content).toMatch(/keep it out of version control/i);
  });

  it('keeps the published CLI version and the manifest version in step', () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const pkg = JSON.parse(readFileSync(join(here, '..', 'package.json'), 'utf8')) as { version: string };
    expect(CLI_VERSION).toBe(pkg.version);
    expect(manifest.version).toBe(CLI_VERSION);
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
      pinnedImages.gatewayImage,
      '--nexus-image',
      pinnedImages.nexusImage,
    ]);
    expect(code).toBe(0);
    const written = readFileSync(join(dir, 'docker-compose.production.yml'), 'utf8');
    expect(written).toContain('conxian-gateway:0.2.0');
    expect(written).toContain('API_PORT=3000');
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

  it('probes the gateway on the path the gateway actually serves', async () => {
    const seen: string[] = [];
    const recordingFetch = (async (input: string | URL | Request) => {
      seen.push(String(input));
      return healthyFetch(input);
    }) as typeof fetch;
    await runPreFlightDiagnostics(validConfig, recordingFetch);
    expect(seen).toContain(`https://gateway.example.com${GATEWAY_HEALTH_PATH}`);
    expect(seen).toContain(`https://nexus.example.com${NEXUS_HEALTH_PATH}`);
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

describe('manifest typing', () => {
  it('exposes the durable store and dashboard wiring the artifacts reference', () => {
    const manifest: DeploymentManifest = generateDeploymentManifest(validConfig, {
      generateSecret: () => 'c'.repeat(64),
    });
    expect(manifest.services.gateway.durableStoreUrl).toBe(validConfig.coreDbUri);
    expect(manifest.services.nexus.databaseUrl).toBe(validConfig.coreDbUri);
    expect(manifest.services.dashboard.coreApiUrl).toBe('http://gateway:3000');
    expect(manifest.services.database.password).toMatch(/^c{64}/);
  });
});

/**
 * Conxian Unified Installer Core (G-66 / G-67)
 *
 * Declarative client configuration, fail-closed validation, deployment manifest
 * generation, and pre-flight connectivity diagnostics across Gateway, Nexus,
 * database, cache, RPC nodes, and the enclave KMS surface.
 *
 * Every variable name, port and health path here is read from the current
 * service source: the gateway's `cmd/gateway/src/config.rs` and
 * `internal/api/src/routes.rs`, and nexus's `src/config.rs` and
 * `src/api/rest.rs`. A generated artifact must be one the shipped image
 * accepts; a variable the service never reads is a defect, not a default.
 *
 * This module is the single source of truth. `services/admin-dashboard` uses a
 * generated copy; `scripts/sync-installer-core.mjs` regenerates it and
 * `check:installer-core-sync` fails CI if the copy goes stale.
 */

type InstallerLogger = { info: (message: string) => void };

let logger: InstallerLogger = { info: () => {} };

/** Hosts (the admin dashboard, the CLI) supply their own log sink. */
export function setInstallerLogger(next: InstallerLogger): void {
  logger = next;
}

export type DeploymentTarget = 'nixos' | 'docker-compose' | 'helm' | 'systemd';
export type Environment = 'production' | 'staging' | 'development';

export const CLI_VERSION = '2026.4.0';

/** Container ports: gateway `API_PORT` and nexus `REST_PORT` both default to 3000. */
export const GATEWAY_PORT = 3000;
export const NEXUS_PORT = 3000;
/** Admin dashboard `PORT`; its Dockerfile exports 3001. */
export const DASHBOARD_PORT = 3001;

/** Host ports the generated compose file publishes by default. */
export const GATEWAY_HOST_PORT = 3000;
export const NEXUS_HOST_PORT = 3001;
export const DASHBOARD_HOST_PORT = 3002;

/**
 * Health endpoints. The gateway mounts its health routes in the public group
 * nested under `/api/v1`; nexus serves `/health` at the root.
 */
export const GATEWAY_HEALTH_PATH = '/api/v1/health';
export const NEXUS_HEALTH_PATH = '/health';

/** Secrets the gateway refuses to start without (`collect_missing_required_env`). */
export const GATEWAY_UNCONDITIONAL_SECRET_KEYS = [
  'SETTLEMENT_INGRESS_SECRET',
  'OFFLINE_QUEUE_SECRET',
] as const;

/**
 * Secrets the gateway requires only when the matching provider is enabled:
 * `FIAT_WEBHOOK_SECRET` for any active fiat `*_MODE`, `HMAC_SECRET` for
 * `INFOBIP_MODE`.
 */
export const GATEWAY_CONDITIONAL_SECRET_KEYS = ['FIAT_WEBHOOK_SECRET', 'HMAC_SECRET'] as const;

/**
 * Every gateway secret the installer generates. Generating a value for a
 * disabled provider is harmless — the gateway ignores it — and means enabling
 * that provider later needs no re-install.
 */
export const GATEWAY_GENERATED_SECRET_KEYS = [
  ...GATEWAY_UNCONDITIONAL_SECRET_KEYS,
  ...GATEWAY_CONDITIONAL_SECRET_KEYS,
] as const;

/** The only persistence mode the gateway accepts for file-backed state. */
export const GATEWAY_PERSISTENCE_MODE = 'exclusive-local-writer';
/** Gateway default (`BILLING_REFERENCE_MAX_AGE_HOURS`): a dated BTC/USD reference older than this refuses to quote. */
export const BILLING_REFERENCE_MAX_AGE_HOURS = 24;


/** State file path inside the gateway container. */
export const GATEWAY_STATE_PATH = '/usr/app/gateway_state.json';

/** Compose-internal Redis, used when the client supplies no `redisUrl`. */
export const DEFAULT_REDIS_URL = 'redis://redis:6379/';

/** PostgreSQL image the nexus compose file runs. */
export const POSTGRES_IMAGE = 'postgres:19';

/** How the gateway prices USD-denominated plans: `sats` uses each plan's own `amount_sats` and never consults a rate. */
export type BillingPricingMode = 'sats' | 'usd';

export interface InstallerConfig {
  environment: Environment;
  /** PostgreSQL/Neon URI: dashboard database, nexus `DATABASE_URL`, gateway durable store. */
  coreDbUri: string;
  bitcoinRpcUrl: string;
  stacksRpcUrl: string;
  /** Nexus Kwil provider endpoint (`KWIL_PROVIDER_URL`); optional. */
  kwilDbUrl?: string;
  /** Nexus Kwil database id (`KWIL_DB_ID`); meaningless without `kwilDbUrl`. */
  kwilDbId?: string;
  /** Gateway bearer token (`API_TOKEN`), issued by the platform as `cx_live_…` or `cx_test_…`. */
  m2mToken: string;
  /** `GATEWAY_JWT_SECRET` (>= 32 chars); the gateway needs it for M2M dual/jwt auth. */
  gatewayJwtSecret: string;
  enclaveKmsKeyArn?: string;
  /** Base URL of the gateway under test, e.g. the loopback origin on port 3000 */
  gatewayBaseUrl?: string;
  /** Base URL of the nexus node under test */
  nexusBaseUrl?: string;
  /** Redis connection string used for the cache reachability probe */
  redisUrl?: string;
  /** Optional enclave/KMS HTTP surface */
  enclaveKmsUrl?: string;
  target: DeploymentTarget;
  /** `FIAT_WEBHOOK_SECRET`; mandatory only when a fiat provider is active. */
  gatewayFiatWebhookSecret?: string;
  /** `SETTLEMENT_INGRESS_SECRET`; always required by the gateway. */
  gatewaySettlementIngressSecret?: string;
  /** `OFFLINE_QUEUE_SECRET`; always required by the gateway. */
  gatewayOfflineQueueSecret?: string;
  /** `HMAC_SECRET`; mandatory only when `INFOBIP_MODE` is active. */
  gatewayHmacSecret?: string;
  /** Dashboard operator key (`ADMIN_DASHBOARD_API_KEY`); generated when absent. */
  dashboardAdminKey?: string;
  /** Set when the client runs a fiat provider (`*_MODE=active`), which makes `FIAT_WEBHOOK_SECRET` mandatory. */
  fiatProvidersEnabled?: boolean;
  /** Set when the client runs `INFOBIP_MODE=active`, which makes `HMAC_SECRET` mandatory. */
  infobipEnabled?: boolean;
  /**
   * How the gateway prices USD-denominated plans. `sats` prices every plan at its own `amount_sats`
   * and never consults a BTC/USD rate; `usd` converts with `billingBtcUsdReference`. Inferred as
   * `usd` when a reference is supplied.
   */
  billingPricingMode?: BillingPricingMode;
  /** `BILLING_BTC_USD_REFERENCE`: USD per BTC, e.g. `96450.00` (`$` and thousands separators accepted). */
  billingBtcUsdReference?: string;
  /**
   * `BILLING_BTC_USD_REFERENCE_AS_OF` (`YYYY-MM-DD`). A dated reference older than the gateway's
   * maximum age is refused at quote time, so an already-stale date is rejected here instead.
   */
  billingBtcUsdReferenceAsOf?: string;
}

export interface ManifestOptions {
  /** Injected in tests; defaults to a CSPRNG-backed generator. */
  generateSecret?: () => string;
}

export interface InstallerValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface ComponentDiagnosticStatus {
  component:
    | 'database'
    | 'gateway'
    | 'nexus'
    | 'cache'
    | 'bitcoin-rpc'
    | 'stacks-rpc'
    | 'enclave'
    | 'm2m-token';
  status: 'healthy' | 'unreachable' | 'misconfigured' | 'unauthorized';
  latencyMs: number;
  details: string;
  version?: string;
}

export interface PreFlightDiagnosticReport {
  passed: boolean;
  overallScore: number;
  components: ComponentDiagnosticStatus[];
  timestampIso: string;
}

export interface DeploymentManifest {
  version: string;
  generatedAt: string;
  environment: Environment;
  target: DeploymentTarget;
  services: {
    gateway: {
      enabled: true;
      apiToken: string;
      jwtSecret: string;
      /** `M2M_GATEWAY_AUTH_MODE`; the gateway defaults to `legacy` (static `API_TOKEN` only). */
      m2mAuthMode: string;
      persistenceMode: string;
      statePath: string;
      redisUrl: string;
      /** `DATABASE_URL`: durable managed-key and onboarding store (the gateway prefers it; `MOR_WEBHOOK_DATABASE_URL` is the legacy alias). */
      durableStoreUrl: string;
      /**
       * How the gateway prices USD-denominated plans. Without a decision, `indie` and `business`
       * answer `503 billing USD reference not configured`, because there is no rate to convert with.
       */
      billing:
        | { mode: 'sats' }
        | { mode: 'usd'; btcUsdReference: string; referenceAsOf: string | null };
      bitcoinRpc: string;
      stacksRpc: string;
      /** Generated or supplied gateway secrets, keyed by the variable the gateway reads. */
      env: Record<string, string>;
    };
    nexus: {
      enabled: true;
      databaseUrl: string;
      redisUrl: string;
      /** Nexus reads `STACKS_NODE_RPC_URL`, not the gateway's `STACKS_RPC_URL`. */
      stacksNodeRpc: string;
      bitcoinRpc: string;
      kwilProviderUrl: string | null;
      kwilDbId: string | null;
      gatewayUrl: string;
    };
    dashboard: { enabled: true; coreApiUrl: string; adminApiKey: string };
    /** Bundled PostgreSQL, used when the client does not point at an external database. */
    database: { image: string; password: string };
  };
  security: { enclaveKmsArn: string; tokenPrefix: string };
}

/** Mirrors the gateway's `parse_usd_per_btc_cents`: `$96,450.00` -> 9645000. */
export function parseUsdPerBtcCents(raw: string): number | null {
  const cleaned = raw.trim().replace(/^\$/, '').replace(/,/g, '');
  if (cleaned === '') return null;
  const [whole, fraction = ''] = cleaned.split('.');
  if (!/^\d+$/.test(whole ?? '') || !/^\d{0,8}$/.test(fraction)) return null;
  const cents = Number(whole) * 100 + Number(`${fraction}00`.slice(0, 2));
  return Number.isFinite(cents) && cents > 0 ? cents : null;
}

/** Age in whole hours of a `YYYY-MM-DD` reference date at UTC midnight, or null when unparseable. */
export function billingReferenceAgeHours(asOf: string, now: Date = new Date()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(asOf.trim())) return null;
  const declared = Date.parse(`${asOf.trim()}T00:00:00Z`);
  if (Number.isNaN(declared)) return null;
  return Math.max(0, Math.floor((now.getTime() - declared) / 3_600_000));
}

/**
 * Validates client installer configuration inputs.
 * Enforces fail-closed validation on required URIs, RPC URLs, and security tokens.
 */
export function validateInstallerConfig(config: Partial<InstallerConfig>): InstallerValidationResult {
  const errors: string[] = [];
  const warnings: string[] = [];

  if (!config.environment) {
    errors.push('Missing environment specification (production | staging | development).');
  }

  if (!config.coreDbUri) {
    errors.push('Missing coreDbUri (PostgreSQL or Neon DB connection string required).');
  } else if (!config.coreDbUri.startsWith('postgres://') && !config.coreDbUri.startsWith('postgresql://')) {
    errors.push('Invalid coreDbUri format: Must start with postgres:// or postgresql://');
  }

  if (!config.bitcoinRpcUrl) {
    errors.push('Missing bitcoinRpcUrl (Bitcoin L1 RPC node endpoint required).');
  } else if (!config.bitcoinRpcUrl.startsWith('http://') && !config.bitcoinRpcUrl.startsWith('https://')) {
    errors.push('Invalid bitcoinRpcUrl format: Must be a valid HTTP or HTTPS URL.');
  }

  if (!config.stacksRpcUrl) {
    errors.push('Missing stacksRpcUrl (Stacks L2 RPC node endpoint required).');
  } else if (!config.stacksRpcUrl.startsWith('http://') && !config.stacksRpcUrl.startsWith('https://')) {
    errors.push('Invalid stacksRpcUrl format: Must be a valid HTTP or HTTPS URL.');
  }

  if (!config.m2mToken) {
    errors.push('Missing m2mToken (Gateway API_TOKEN bearer required).');
  } else if (!config.m2mToken.startsWith('cx_live_') && !config.m2mToken.startsWith('cx_test_')) {
    errors.push('Invalid m2mToken prefix: Must begin with cx_live_ or cx_test_');
  }

  if (!config.gatewayJwtSecret) {
    errors.push('Missing gatewayJwtSecret (Gateway JWT secret required).');
  } else if (config.gatewayJwtSecret.length < 32) {
    errors.push('Insecure gatewayJwtSecret: Must be at least 32 characters in length.');
  }

  const suppliedGatewaySecrets: Array<[string, string | undefined]> = [
    ['SETTLEMENT_INGRESS_SECRET', config.gatewaySettlementIngressSecret],
    ['OFFLINE_QUEUE_SECRET', config.gatewayOfflineQueueSecret],
    ['FIAT_WEBHOOK_SECRET', config.gatewayFiatWebhookSecret],
    ['HMAC_SECRET', config.gatewayHmacSecret],
  ];
  for (const [key, value] of suppliedGatewaySecrets) {
    if (value !== undefined && value.length < 32) {
      errors.push(`Insecure ${key}: Must be at least 32 characters in length when supplied.`);
    }
  }

  if (config.fiatProvidersEnabled && !config.gatewayFiatWebhookSecret) {
    errors.push(
      'Missing gatewayFiatWebhookSecret: FIAT_WEBHOOK_SECRET is required when a fiat provider mode is active.'
    );
  }
  if (config.infobipEnabled && !config.gatewayHmacSecret) {
    errors.push('Missing gatewayHmacSecret: HMAC_SECRET is required when INFOBIP_MODE is active.');
  }
  if (
    config.gatewayFiatWebhookSecret &&
    config.gatewaySettlementIngressSecret &&
    config.gatewayFiatWebhookSecret === config.gatewaySettlementIngressSecret
  ) {
    errors.push(
      'gatewaySettlementIngressSecret must differ from gatewayFiatWebhookSecret: the gateway refuses to start when they match.'
    );
  }

  if (!config.kwilDbUrl) {
    warnings.push(
      config.kwilDbId
        ? 'kwilDbId is set without kwilDbUrl; KWIL_DB_ID selects a database on a provider that is not configured.'
        : 'kwilDbUrl not specified; the Nexus Glass Node will run without a Kwil provider.'
    );
  }

  if (!config.redisUrl) {
    warnings.push(`redisUrl not specified; generated targets fall back to ${DEFAULT_REDIS_URL} inside the compose network.`);
  }

  if (!config.gatewayBaseUrl) {
    warnings.push('gatewayBaseUrl not specified; preflight cannot probe the gateway health endpoint.');
  }

  if (!config.nexusBaseUrl) {
    warnings.push('nexusBaseUrl not specified; preflight cannot probe the nexus health endpoint.');
  }

  if (!config.enclaveKmsKeyArn) {
    warnings.push('enclaveKmsKeyArn not specified; hardware enclave signing will run in software mode.');
  }

  const billingMode = config.billingPricingMode ?? (config.billingBtcUsdReference ? 'usd' : undefined);
  if (config.billingPricingMode !== undefined && billingMode === undefined) {
    errors.push('Invalid billingPricingMode: Must be sats or usd.');
  }
  if (billingMode === 'sats') {
    if (config.billingBtcUsdReference) {
      warnings.push(
        'billingBtcUsdReference is ignored when billingPricingMode is sats: the gateway prices every plan at its own amount_sats.'
      );
    }
  } else if (billingMode === 'usd') {
    if (!config.billingBtcUsdReference) {
      errors.push(
        'Missing billingBtcUsdReference: BILLING_PRICING_MODE=usd needs a USD-per-BTC rate, or set billingPricingMode to sats.'
      );
    } else if (parseUsdPerBtcCents(config.billingBtcUsdReference) === null) {
      errors.push('Invalid billingBtcUsdReference: Must be a positive USD price per BTC, e.g. "96450.00".');
    }
    const asOf = config.billingBtcUsdReferenceAsOf;
    if (asOf === undefined) {
      warnings.push(
        'billingBtcUsdReferenceAsOf not set: the reference is undated, so the gateway cannot check its freshness.'
      );
    } else {
      const ageHours = billingReferenceAgeHours(asOf);
      if (ageHours === null) {
        errors.push('Invalid billingBtcUsdReferenceAsOf: Must be a YYYY-MM-DD date.');
      } else if (ageHours > BILLING_REFERENCE_MAX_AGE_HOURS) {
        errors.push(
          `Stale billingBtcUsdReferenceAsOf: ${asOf} is ${ageHours}h old and the gateway refuses to quote beyond ${BILLING_REFERENCE_MAX_AGE_HOURS}h. Refresh the rate.`
        );
      }
    }
  } else {
    errors.push(
      'Missing billing pricing decision: USD-priced plans (indie, business) answer 503 billing USD reference not configured. ' +
        'Set billingPricingMode to "sats" to price every plan at its own amount_sats, or supply billingBtcUsdReference.'
    );
  }

  const valid = errors.length === 0;

  logger.info(`Validated installer config: valid=${valid}, errors=${errors.length}, warnings=${warnings.length}`);

  return { valid, errors, warnings };
}

/**
 * Generates a deployment manifest object for client infrastructure automation (NixOS/Docker/Helm).
 */
export function generateDeploymentManifest(
  config: InstallerConfig,
  options: ManifestOptions = {}
): DeploymentManifest {
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    throw new Error(`Cannot generate deployment manifest from invalid configuration: ${validation.errors.join('; ')}`);
  }

  const generateSecret = options.generateSecret ?? defaultSecretGenerator;
  const supplied: Record<(typeof GATEWAY_GENERATED_SECRET_KEYS)[number], string | undefined> = {
    SETTLEMENT_INGRESS_SECRET: config.gatewaySettlementIngressSecret,
    OFFLINE_QUEUE_SECRET: config.gatewayOfflineQueueSecret,
    FIAT_WEBHOOK_SECRET: config.gatewayFiatWebhookSecret,
    HMAC_SECRET: config.gatewayHmacSecret,
  };

  // The gateway panics when the settlement and fiat secrets match, so every
  // generated value must be distinct — including from a supplied one.
  const used = new Set<string>(
    Object.values(supplied).filter((value): value is string => value !== undefined)
  );
  const uniqueSecret = (): string => {
    const base = generateSecret();
    let candidate = base;
    let attempt = 0;
    while (used.has(candidate)) {
      attempt += 1;
      candidate = `${base}-${attempt}`;
    }
    used.add(candidate);
    return candidate;
  };

  const gatewayEnv: Record<string, string> = {};
  for (const key of GATEWAY_GENERATED_SECRET_KEYS) {
    gatewayEnv[key] = supplied[key] ?? uniqueSecret();
  }

  const redisUrl = config.redisUrl ?? DEFAULT_REDIS_URL;

  // Validation already refused a config with no pricing decision, so this is a total mapping.
  let billing: DeploymentManifest['services']['gateway']['billing'];
  if ((config.billingPricingMode ?? 'usd') === 'sats') {
    billing = { mode: 'sats' };
  } else {
    const btcUsdReference = config.billingBtcUsdReference;
    if (!btcUsdReference) {
      throw new Error('billingBtcUsdReference is required when billingPricingMode is usd');
    }
    billing = {
      mode: 'usd',
      btcUsdReference,
      referenceAsOf: config.billingBtcUsdReferenceAsOf?.trim() ?? null,
    };
  }

  return {
    version: CLI_VERSION,
    generatedAt: new Date().toISOString(),
    environment: config.environment,
    target: config.target,
    services: {
      gateway: {
        enabled: true,
        apiToken: config.m2mToken,
        jwtSecret: config.gatewayJwtSecret,
        m2mAuthMode: 'legacy',
        persistenceMode: GATEWAY_PERSISTENCE_MODE,
        statePath: GATEWAY_STATE_PATH,
        redisUrl,
        durableStoreUrl: config.coreDbUri,
        billing,
        bitcoinRpc: config.bitcoinRpcUrl,
        stacksRpc: config.stacksRpcUrl,
        env: gatewayEnv,
      },
      nexus: {
        enabled: true,
        databaseUrl: config.coreDbUri,
        redisUrl,
        stacksNodeRpc: config.stacksRpcUrl,
        bitcoinRpc: config.bitcoinRpcUrl,
        kwilProviderUrl: config.kwilDbUrl ?? null,
        kwilDbId: config.kwilDbId ?? null,
        gatewayUrl: `http://gateway:${GATEWAY_PORT}`,
      },
      dashboard: {
        enabled: true,
        coreApiUrl: `http://gateway:${GATEWAY_PORT}`,
        adminApiKey: config.dashboardAdminKey ?? uniqueSecret(),
      },
      database: { image: POSTGRES_IMAGE, password: uniqueSecret() },
    },
    security: {
      enclaveKmsArn: config.enclaveKmsKeyArn || 'software-vault',
      tokenPrefix: config.m2mToken.substring(0, 8),
    },
  };
}

function defaultSecretGenerator(): string {
  const webCrypto = globalThis.crypto;
  if (!webCrypto?.getRandomValues) {
    throw new Error('No CSPRNG available to generate gateway secrets');
  }
  const bytes = new Uint8Array(32);
  webCrypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/**
 * Executes an end-to-end 8-point pre-flight connectivity diagnostic check across all client assets.
 * Evaluates DB, Gateway, Nexus, RPC nodes, and M2M authorization status before boot.
 */

const DIAG_TIMEOUT_MS = 3000;

type DiagStatus = ComponentDiagnosticStatus['status'];

interface ProbeResult {
  status: DiagStatus;
  latencyMs: number;
  details: string;
}

function isHttpUrl(value?: string): value is string {
  return !!value && (value.startsWith('http://') || value.startsWith('https://'));
}

function defaultPortFor(protocol: string): number {
  if (protocol === 'postgres:' || protocol === 'postgresql:') return 5432;
  if (protocol === 'redis:') return 6379;
  return 0;
}

/**
 * Establishes a real TCP connection. A connection string that merely *looks* valid is not
 * evidence that the endpoint exists, so this never reports healthy without a completed connect.
 */
async function tcpProbe(uri: string | undefined, timeoutMs = DIAG_TIMEOUT_MS): Promise<ProbeResult> {
  if (!uri) {
    return { status: 'misconfigured', latencyMs: 0, details: 'No connection URI configured.' };
  }

  let host: string;
  let port: number;
  try {
    const parsed = new URL(uri);
    host = parsed.hostname;
    port = Number(parsed.port) || defaultPortFor(parsed.protocol);
  } catch {
    return { status: 'misconfigured', latencyMs: 0, details: 'Connection URI is not parseable.' };
  }

  if (!host || !port) {
    return { status: 'misconfigured', latencyMs: 0, details: 'Connection URI has no resolvable host or port.' };
  }

  const started = Date.now();
  try {
    const net = await import('node:net');
    await new Promise<void>((resolve, reject) => {
      const socket = net.connect({ host, port });
      const finish = (error?: Error) => {
        socket.destroy();
        if (error) reject(error);
        else resolve();
      };
      socket.setTimeout(timeoutMs);
      socket.once('connect', () => finish());
      socket.once('timeout', () => finish(new Error(`timed out after ${timeoutMs}ms`)));
      socket.once('error', (error: Error) => finish(error));
    });
    return {
      status: 'healthy',
      latencyMs: Date.now() - started,
      details: `TCP connection to ${host}:${port} established.`,
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const runtimeCannotProbe = /node:net|Cannot find module|not implemented/i.test(message);
    return {
      status: runtimeCannotProbe ? 'misconfigured' : 'unreachable',
      latencyMs: Date.now() - started,
      details: runtimeCannotProbe
        ? 'TCP probing is unavailable in this runtime; the endpoint could not be verified.'
        : `TCP connection to ${host}:${port} failed: ${message}`,
    };
  }
}

async function httpProbe(
  component: ComponentDiagnosticStatus['component'],
  baseUrl: string | undefined,
  path: string,
  fetchImpl: typeof fetch | null,
  timeoutMs = DIAG_TIMEOUT_MS
): Promise<ComponentDiagnosticStatus> {
  if (!isHttpUrl(baseUrl)) {
    return { component, status: 'misconfigured', latencyMs: 0, details: `No HTTP endpoint configured for ${component}.` };
  }
  if (!fetchImpl) {
    return { component, status: 'unreachable', latencyMs: 0, details: `No fetch implementation available; ${component} was not probed.` };
  }

  const started = Date.now();
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const res = await fetchImpl(`${baseUrl.replace(/\/$/, '')}${path}`, {
      method: 'GET',
      signal: controller?.signal,
    });
    if (timer) clearTimeout(timer);
    return {
      component,
      status: res.ok ? 'healthy' : 'unreachable',
      latencyMs: Date.now() - started,
      details: `${component} responded HTTP ${res.status} at ${path}.`,
    };
  } catch (error) {
    if (timer) clearTimeout(timer);
    const message = error instanceof Error ? error.message : String(error);
    return { component, status: 'unreachable', latencyMs: Date.now() - started, details: `${component} probe failed: ${message}` };
  }
}

async function jsonRpcProbe(
  component: ComponentDiagnosticStatus['component'],
  url: string | undefined,
  method: string,
  fetchImpl: typeof fetch | null,
  timeoutMs = DIAG_TIMEOUT_MS
): Promise<ComponentDiagnosticStatus> {
  if (!isHttpUrl(url)) {
    return { component, status: 'misconfigured', latencyMs: 0, details: `No HTTP endpoint configured for ${component}.` };
  }
  if (!fetchImpl) {
    return { component, status: 'unreachable', latencyMs: 0, details: `No fetch implementation available; ${component} was not probed.` };
  }

  const started = Date.now();
  try {
    const res = await fetchImpl(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '1.0', id: 'preflight', method, params: [] }),
      signal: typeof AbortSignal !== 'undefined' ? AbortSignal.timeout(timeoutMs) : undefined,
    });
    const latencyMs = Date.now() - started;
    if (!res.ok) {
      return { component, status: 'unreachable', latencyMs, details: `${component} responded HTTP ${res.status}.` };
    }
    const body = (await res.json()) as { result?: unknown; error?: unknown };
    if (body.error) {
      return { component, status: 'misconfigured', latencyMs, details: `${component} returned a JSON-RPC error for ${method}.` };
    }
    return { component, status: 'healthy', latencyMs, details: `${component} answered ${method}.` };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return { component, status: 'unreachable', latencyMs: Date.now() - started, details: `${component} probe failed: ${message}` };
  }
}

export async function runPreFlightDiagnostics(
  config: InstallerConfig,
  customFetch?: typeof fetch
): Promise<PreFlightDiagnosticReport> {
  const fetchImpl = customFetch || (typeof fetch !== 'undefined' ? fetch : null);
  const components: ComponentDiagnosticStatus[] = [];

  // 1. Database — real TCP reachability. A well-formed URI is not evidence of a live server.
  const db = await tcpProbe(config.coreDbUri);
  components.push({ component: 'database', ...db });

  // 2. Gateway API — the gateway itself. Probing the Stacks node and calling it the gateway
  //    reported a dead gateway as healthy.
  components.push(await httpProbe('gateway', config.gatewayBaseUrl, GATEWAY_HEALTH_PATH, fetchImpl));

  // 3. Nexus Glass Node
  components.push(await httpProbe('nexus', config.nexusBaseUrl, NEXUS_HEALTH_PATH, fetchImpl));

  // 4. Cache (Redis) reachability
  const cache = await tcpProbe(config.redisUrl, 2000);
  components.push({ component: 'cache', ...cache });

  // 5. Bitcoin L1 RPC — a real JSON-RPC round trip.
  components.push(await jsonRpcProbe('bitcoin-rpc', config.bitcoinRpcUrl, 'getblockcount', fetchImpl));

  // 6. Stacks L2 RPC — a real /v2/info round trip.
  components.push(await httpProbe('stacks-rpc', config.stacksRpcUrl, '/v2/info', fetchImpl));

  // 7. Enclave / KMS surface
  components.push(
    config.enclaveKmsUrl
      ? await httpProbe('enclave', config.enclaveKmsUrl, '/health', fetchImpl)
      : {
          component: 'enclave',
          status: 'misconfigured',
          latencyMs: 0,
          details: 'No enclave KMS endpoint configured; hardware-backed signing is unavailable.',
        }
  );

  // 8. M2M token — format only. Scope enforcement happens at the gateway, not here.
  // A missing token is an "unauthorized" finding, not a crash: a preflight that
  // throws on an absent token cannot tell you the token is absent.
  const m2mStart = Date.now();
  const m2mToken = typeof config.m2mToken === 'string' ? config.m2mToken : '';
  const tokenValid = m2mToken.startsWith('cx_live_') || m2mToken.startsWith('cx_test_');
  components.push({
    component: 'm2m-token',
    status: tokenValid ? 'healthy' : 'unauthorized',
    latencyMs: Date.now() - m2mStart,
    details: tokenValid
      ? 'M2M token carries a valid prefix (format check only; scopes are enforced by the gateway).'
      : 'M2M token missing valid cx_live_ or cx_test_ prefix.',
  });

  const healthyCount = components.filter((c) => c.status === 'healthy').length;
  const overallScore = Math.round((healthyCount / components.length) * 100);
  const passed = healthyCount === components.length;

  logger.info(`Executed preflight diagnostics: passed=${passed}, score=${overallScore}, healthy=${healthyCount}/${components.length}`);

  return {
    passed,
    overallScore,
    components,
    timestampIso: new Date().toISOString(),
  };
}

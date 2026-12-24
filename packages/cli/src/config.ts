/**
 * Client configuration: on-disk JSON, environment binding, and secret handling.
 *
 * A client configuration holds real credentials, so it is written with owner-only
 * permissions and never logged in full.
 */

import { chmodSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import type { Environment, InstallerConfig } from './installer.js';
import { validateInstallerConfig } from './installer.js';

export const DEFAULT_CONFIG_PATH = 'conxian.json';

/** Keys whose values must never be echoed back to a terminal or a log. */
export const SECRET_KEYS: ReadonlyArray<keyof InstallerConfig> = [
  'm2mToken',
  'gatewayJwtSecret',
  'gatewayFiatWebhookSecret',
  'gatewaySettlementIngressSecret',
  'gatewayHmacSecret',
  'gatewayOfflineQueueSecret',
  'dashboardAdminKey',
];

export function redactConfig(config: Partial<InstallerConfig>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(config)) {
    if (value === undefined) continue;
    const text = String(value);
    out[key] = (SECRET_KEYS as ReadonlyArray<string>).includes(key) ? `${text.slice(0, 8)}…redacted` : text;
  }
  return out;
}

export interface LoadedConfig {
  config: InstallerConfig;
  path: string;
  source: 'file' | 'environment';
}

const ENV_BINDINGS: ReadonlyArray<[keyof InstallerConfig, string]> = [
  ['environment', 'CONXIAN_ENVIRONMENT'],
  ['coreDbUri', 'CONXIAN_CORE_DB_URI'],
  ['bitcoinRpcUrl', 'CONXIAN_BITCOIN_RPC_URL'],
  ['stacksRpcUrl', 'CONXIAN_STACKS_RPC_URL'],
  ['kwilDbUrl', 'CONXIAN_KWIL_DB_URL'],
  ['kwilDbId', 'CONXIAN_KWIL_DB_ID'],
  ['m2mToken', 'CONXIAN_M2M_TOKEN'],
  ['gatewayJwtSecret', 'CONXIAN_GATEWAY_JWT_SECRET'],
  ['enclaveKmsKeyArn', 'CONXIAN_ENCLAVE_KMS_KEY_ARN'],
  ['gatewayBaseUrl', 'CONXIAN_GATEWAY_BASE_URL'],
  ['nexusBaseUrl', 'CONXIAN_NEXUS_BASE_URL'],
  ['redisUrl', 'CONXIAN_REDIS_URL'],
  ['enclaveKmsUrl', 'CONXIAN_ENCLAVE_KMS_URL'],
  ['target', 'CONXIAN_TARGET'],
  ['gatewayFiatWebhookSecret', 'CONXIAN_GATEWAY_FIAT_WEBHOOK_SECRET'],
  ['gatewaySettlementIngressSecret', 'CONXIAN_GATEWAY_SETTLEMENT_INGRESS_SECRET'],
  ['gatewayHmacSecret', 'CONXIAN_GATEWAY_HMAC_SECRET'],
  ['gatewayOfflineQueueSecret', 'CONXIAN_GATEWAY_OFFLINE_QUEUE_SECRET'],
  ['dashboardAdminKey', 'CONXIAN_DASHBOARD_ADMIN_KEY'],
  ['billingPricingMode', 'CONXIAN_BILLING_PRICING_MODE'],
  ['billingBtcUsdReference', 'CONXIAN_BILLING_BTC_USD_REFERENCE'],
  ['billingBtcUsdReferenceAsOf', 'CONXIAN_BILLING_BTC_USD_REFERENCE_AS_OF'],
];

/** Boolean bindings; the gateway's own flags accept these same truthy spellings. */
const BOOLEAN_ENV_BINDINGS: ReadonlyArray<[keyof InstallerConfig, string]> = [
  ['fiatProvidersEnabled', 'CONXIAN_FIAT_PROVIDERS_ENABLED'],
  ['infobipEnabled', 'CONXIAN_INFOBIP_ENABLED'],
];

const TRUTHY = new Set(['1', 'true', 'yes', 'on']);

/** Builds a configuration from `CONXIAN_*` variables, for CI and container entrypoints. */
export function configFromEnv(env: NodeJS.ProcessEnv = process.env): Partial<InstallerConfig> {
  const config: Record<string, unknown> = {};
  for (const [key, variable] of ENV_BINDINGS) {
    const value = env[variable];
    if (value !== undefined && value !== '') config[key] = value;
  }
  for (const [key, variable] of BOOLEAN_ENV_BINDINGS) {
    const value = env[variable];
    if (value !== undefined && value !== '') config[key] = TRUTHY.has(value.trim().toLowerCase());
  }
  return config as Partial<InstallerConfig>;
}

export function loadConfigFile(path: string): Partial<InstallerConfig> {
  if (!existsSync(path)) {
    throw new Error(`Configuration file not found: ${path}. Create one with: conxian init`);
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    throw new Error(`Configuration file ${path} is not valid JSON: ${(error as Error).message}`);
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    throw new Error(`Configuration file ${path} must contain a JSON object.`);
  }
  return parsed as Partial<InstallerConfig>;
}

/**
 * Resolves configuration with an explicit precedence: flags, then environment,
 * then file. Higher-precedence sources win per key rather than wholesale, so a
 * CI run can override one value without restating the rest.
 */
export function resolveConfig(options: {
  path?: string;
  env?: NodeJS.ProcessEnv;
  overrides?: Partial<InstallerConfig>;
}): LoadedConfig {
  const path = options.path ?? DEFAULT_CONFIG_PATH;
  const fromFile = existsSync(path) ? loadConfigFile(path) : {};
  const fromEnv = configFromEnv(options.env);
  const merged = { ...fromFile, ...fromEnv, ...(options.overrides ?? {}) } as Partial<InstallerConfig>;
  const source: 'file' | 'environment' = Object.keys(fromFile).length > 0 ? 'file' : 'environment';
  return { config: merged as InstallerConfig, path, source };
}

export function writeConfigFile(path: string, config: Partial<InstallerConfig>): void {
  const validation = validateInstallerConfig(config);
  if (!validation.valid) {
    throw new Error(`Refusing to write an invalid configuration: ${validation.errors.join('; ')}`);
  }
  writeFileSync(path, JSON.stringify(config, null, 2) + '\n', { encoding: 'utf8', mode: 0o600 });
  // writeFileSync honours umask on some platforms; enforce it regardless.
  chmodSync(path, 0o600);
}

export function describeEnvironment(value: string | undefined): Environment {
  if (value === 'production' || value === 'staging' || value === 'development') return value;
  throw new Error(`Invalid environment ${JSON.stringify(value)}. Expected production | staging | development.`);
}

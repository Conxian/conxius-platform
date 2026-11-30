/**
 * Continuous post-install health and recovery (the "G-67 is only pre-flight" gap).
 *
 * `doctor` re-runs the fail-closed diagnostics and then classifies each failure
 * into a remediation the client can act on. It deliberately separates what it
 * *detects* from what it *changes*: detection is always safe, and the only
 * mutations it will perform are local and explicitly requested.
 */

import type { ComponentDiagnosticStatus, InstallerConfig, PreFlightDiagnosticReport } from './installer.js';
import { runPreFlightDiagnostics } from './installer.js';

export type FailureClass =
  | 'nexus-safety-mode'
  | 'ephemeral-cache'
  | 'dns-drift'
  | 'auth'
  | 'unreachable'
  | 'misconfigured'
  | 'unknown';

export interface Remediation {
  component: ComponentDiagnosticStatus['component'];
  failureClass: FailureClass;
  /** What was observed, in the client's terms. */
  observation: string;
  /** Ordered actions. The first is always safe and local. */
  steps: string[];
  /** True only when @conxian/cli can perform the fix itself. */
  automated: boolean;
}

export interface DoctorReport {
  passed: boolean;
  checkedAtIso: string;
  diagnostics: PreFlightDiagnosticReport;
  remediations: Remediation[];
  /** True when the stack changed state since the previous poll. */
  changed?: boolean;
}

const SAFETY_MODE_PATTERN = /safety[-\s]?mode|degraded|halted|paused/i;

function classify(component: ComponentDiagnosticStatus): FailureClass {
  if (component.status === 'healthy') return 'unknown';
  if (component.status === 'unauthorized') return 'auth';
  if (component.status === 'misconfigured') return 'misconfigured';
  if (component.component === 'nexus' && SAFETY_MODE_PATTERN.test(component.details)) {
    return 'nexus-safety-mode';
  }
  if (component.component === 'cache') return 'ephemeral-cache';
  if (/ENOTFOUND|EAI_AGAIN|getaddrinfo|no such host/i.test(component.details)) return 'dns-drift';
  return 'unreachable';
}

const GUIDANCE: Record<FailureClass, (component: ComponentDiagnosticStatus['component']) => string[]> = {
  'nexus-safety-mode': (component) => [
    `Check the ${component} container logs for the safety-mode trigger before restarting it.`,
    `Confirm the Bitcoin RPC it points at is fully synced; Nexus enters safety mode when its chain view is behind.`,
    `Restart ${component} only after the upstream RPC reports a caught-up height.`,
  ],
  'ephemeral-cache': () => [
    'Confirm the cache is configured with append-only persistence, not an in-memory default.',
    'Set a durable volume for the cache so a restart does not silently drop the M2M replay store.',
    'Re-run: conxian doctor',
  ],
  'dns-drift': (component) => [
    `Resolve the ${component} hostname from this machine and confirm it matches the endpoint you configured.`,
    'Check for a stale hosts entry or a proxy alias pointing at a decommissioned origin.',
    'Re-run: conxian doctor',
  ],
  auth: () => [
    'Confirm the M2M token is the one issued for this environment, not a staging token.',
    'Verify the token has not expired, then confirm its scopes at the Gateway.',
    'Re-run: conxian doctor',
  ],
  unreachable: (component) => [
    `Confirm ${component} is running and listening on the configured host and port.`,
    `Check that no firewall or network policy blocks this machine from ${component}.`,
    'Re-run: conxian doctor',
  ],
  misconfigured: (component) => [
    `Set a value for ${component}; it is currently absent or unparseable.`,
    'Run: conxian validate --config <path>',
  ],
  unknown: (component) => [`Inspect ${component} manually; the failure did not match a known class.`],
};

export function classifyFailures(
  report: PreFlightDiagnosticReport
): Remediation[] {
  return report.components
    .filter((component) => component.status !== 'healthy')
    .map((component) => {
      const failureClass = classify(component);
      return {
        component: component.component,
        failureClass,
        observation: component.details,
        steps: GUIDANCE[failureClass](component.component),
        automated: false,
      };
    });
}

export async function runDoctor(
  config: InstallerConfig,
  options: { fetchImpl?: typeof fetch } = {}
): Promise<DoctorReport> {
  const diagnostics = await runPreFlightDiagnostics(config, options.fetchImpl);
  return {
    passed: diagnostics.passed,
    checkedAtIso: diagnostics.timestampIso,
    diagnostics,
    remediations: classifyFailures(diagnostics),
  };
}

/**
 * Polls the stack and reports only state transitions, so a long-running watch
 * does not spam an operator with an unchanged failure every interval.
 */
export async function watchDoctor(
  config: InstallerConfig,
  options: {
    fetchImpl?: typeof fetch;
    intervalMs?: number;
    /** Stop after this many polls. Defaults to one poll for testability. */
    maxPolls?: number;
    onPoll?: (report: DoctorReport) => void;
    sleep?: (ms: number) => Promise<void>;
  } = {}
): Promise<DoctorReport[]> {
  const intervalMs = options.intervalMs ?? 30_000;
  const maxPolls = options.maxPolls ?? 1;
  const sleep = options.sleep ?? ((ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms)));
  const reports: DoctorReport[] = [];
  let previousSignature: string | null = null;

  for (let poll = 0; poll < maxPolls; poll += 1) {
    const report = await runDoctor(config, { fetchImpl: options.fetchImpl });
    const signature = report.diagnostics.components
      .map((component) => `${component.component}:${component.status}`)
      .join('|');
    report.changed = signature !== previousSignature;
    previousSignature = signature;
    reports.push(report);
    options.onPoll?.(report);
    if (poll < maxPolls - 1) await sleep(intervalMs);
  }

  return reports;
}

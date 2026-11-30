/**
 * Capability registry loader.
 *
 * Maps `schemas/capabilities.json` into the claim shape that
 * `capability-disposition.ts` resolves. The mapping is pure so it can be tested
 * without a filesystem; the loader fails closed, returning an explicit
 * unavailable state rather than an empty list that would read as "no capabilities
 * exist" when the real answer is "the registry could not be read".
 */

import { readFileSync } from "fs";
import { resolve } from "path";
import type { CapabilityClaim, CapabilityScope, EvidenceDimension } from "./capability-disposition";

export type RegistryLoad =
  | { state: "loaded"; registry: unknown; source: string }
  | { state: "unavailable"; detail: string };

const CANDIDATE_ROOTS = ["", "../..", "../../..", "../../../.."];

export const REGISTRY_FILENAME = "schemas/capabilities.json";

export function loadCapabilityRegistry(baseDir: string = process.cwd()): RegistryLoad {
  const attempted: string[] = [];
  for (const root of CANDIDATE_ROOTS) {
    const path = resolve(baseDir, root, REGISTRY_FILENAME);
    attempted.push(path);
    try {
      return { state: "loaded", registry: JSON.parse(readFileSync(path, "utf-8")), source: path };
    } catch {
      continue;
    }
  }
  return {
    state: "unavailable",
    detail: `Capability registry could not be read from any candidate root (${attempted.length} attempted). Capabilities are unavailable, not empty.`
  };
}

const EVIDENCE_CLASSES = new Set(["none", "declaration-only", "code-presence", "prototype-only", "provider-manifest", "independent-review"]);
const SIDE_EFFECT_OPERATIONS: Record<string, string[]> = { read: ["read"], write: ["write"] };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function str(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/** Repository owner -> capability namespace, so ids stay unique across owners. */
function namespace(ownerRepository: string): string {
  const segment = ownerRepository.split("/").pop() ?? ownerRepository;
  return segment.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "unknown";
}

export type RegistryMapping = {
  claims: CapabilityClaim[];
  scope: CapabilityScope;
  providerId: string | null;
  registryTitle: string;
  /** Records rejected before they became claims, with the reason. */
  rejected: { id: string; reason: string }[];
};

/**
 * Convert registry records into claims. A record is only mapped when its
 * disposition is structurally usable; anything else is reported as rejected
 * rather than silently dropped or optimistically defaulted.
 */
export function registryToClaims(registry: unknown): RegistryMapping {
  const rejected: { id: string; reason: string }[] = [];
  if (!isRecord(registry)) {
    return { claims: [], scope: "unknown", providerId: null, registryTitle: "", rejected: [{ id: "<registry>", reason: "registry is not an object" }] };
  }

  const status = isRecord(registry.registryStatus) ? registry.registryStatus : {};
  const scope: CapabilityScope = status.scope === "bitcoin-l1" || status.scope === "universal-chain" ? status.scope : "unknown";
  const providerId = typeof status.providerId === "string" ? status.providerId : null;
  const records = Array.isArray(registry.capabilities) ? registry.capabilities : [];
  const claims: CapabilityClaim[] = [];

  for (const record of records) {
    if (!isRecord(record)) {
      rejected.push({ id: "<record>", reason: "capability record is not an object" });
      continue;
    }
    const id = str(record.id);
    const disposition = record.disposition;
    if (!id) {
      rejected.push({ id: "<unnamed>", reason: "capability record has no id" });
      continue;
    }
    if (!isRecord(disposition)) {
      rejected.push({ id, reason: "capability record has no disposition" });
      continue;
    }

    const ownerRepository = str(disposition.ownerRepository);
    if (!ownerRepository.includes("/")) {
      rejected.push({ id, reason: "disposition.ownerRepository is not a repository identifier" });
      continue;
    }
    const evidenceClass = str(disposition.evidence);
    if (!EVIDENCE_CLASSES.has(evidenceClass)) {
      rejected.push({ id, reason: `unknown evidence class ${JSON.stringify(evidenceClass)}` });
      continue;
    }
    const lifecycleState = str(disposition.lifecycleState);
    if (!lifecycleState) {
      rejected.push({ id, reason: "disposition has no lifecycleState" });
      continue;
    }

    const refs = Array.isArray(disposition.evidenceRefs) ? disposition.evidenceRefs.filter((ref): ref is string => typeof ref === "string") : [];
    const sideEffect = str(record.sideEffectClass);
    const evidence: CapabilityClaim["evidence"] = { references: refs };
    // A registry declaration is not provider evidence, so no dimension is
    // 'evidenced' unless the disposition explicitly claims independent review.
    if (evidenceClass === "independent-review") {
      for (const dimension of ["api", "implementation", "integration", "independentReview", "productionSupport"] as EvidenceDimension[]) {
        evidence[dimension] = "evidenced";
      }
    }

    claims.push({
      capabilityId: `${namespace(ownerRepository)}.${id}`,
      ownerRepository,
      lifecycleState,
      operationClasses: SIDE_EFFECT_OPERATIONS[sideEffect] ?? ["read"],
      bitcoinRooted: disposition.bitcoinRooted === true,
      aggregateOnly: false,
      custody: false,
      evidenceObservedAt: typeof record.lastUpdated === "string" ? record.lastUpdated : undefined,
      maxEvidenceAgeSeconds: 31536000,
      evidence
    });
  }

  return { claims, scope, providerId, registryTitle: str(registry.title), rejected };
}

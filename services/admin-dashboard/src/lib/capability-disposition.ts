/**
 * Capability disposition resolution.
 *
 * Turns provider claims and static registry declarations into the four lifecycle
 * states an operator is allowed to see, and refuses to promote anything it cannot
 * substantiate. Mirrors `scripts/verify_provider_capabilities.py`; the Python gate
 * validates the committed artifact at CI time, this module decides what the UI may
 * render at request time.
 */

export type CapabilityLifecycleState =
  | "known"
  | "configured"
  | "healthy"
  | "production-supported"
  | "unavailable"
  | "historical";

export type EvidenceClass =
  | "none"
  | "declaration-only"
  | "code-presence"
  | "prototype-only"
  | "provider-manifest"
  | "independent-review";

export type Freshness = "fresh" | "stale" | "unknown";

export type CapabilityScope = "bitcoin-l1" | "universal-chain" | "unknown";

export type CapabilityDisposition = {
  capabilityId: string;
  ownerRepository: string;
  lifecycleState: CapabilityLifecycleState;
  productionSupported: boolean;
  evidence: EvidenceClass;
  evidenceRefs: string[];
  evidenceObservedAt: string | null;
  freshness: Freshness;
  scope: CapabilityScope;
  bitcoinRooted: boolean;
  operationClasses: string[];
  /** Why this capability is not production-supported. Empty only when it is. */
  unavailableReason: string;
};

/** A provider claim, before disposition. Field names follow the manifest contract. */
export type CapabilityClaim = {
  capabilityId: string;
  ownerRepository: string;
  lifecycleState: string;
  operationClasses?: string[];
  bitcoinRooted?: boolean;
  aggregateOnly?: boolean;
  custody?: boolean;
  evidenceObservedAt?: string;
  maxEvidenceAgeSeconds?: number;
  evidence?: Partial<Record<EvidenceDimension, string>> & { references?: string[] };
};

export type EvidenceDimension = "api" | "implementation" | "integration" | "independentReview" | "productionSupport";

export const EVIDENCE_DIMENSIONS: readonly EvidenceDimension[] = [
  "api",
  "implementation",
  "integration",
  "independentReview",
  "productionSupport"
];

export const LIFECYCLE_ORDER: readonly CapabilityLifecycleState[] = [
  "production-supported",
  "healthy",
  "configured",
  "known",
  "unavailable",
  "historical"
];

export const LIFECYCLE_LABEL: Record<CapabilityLifecycleState, string> = {
  "production-supported": "Production supported",
  healthy: "Healthy",
  configured: "Configured",
  known: "Known",
  unavailable: "Unavailable",
  historical: "Historical"
};

const EVIDENCED = "evidenced";
const DEFAULT_MAX_AGE_SECONDS = 604800;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function evidenceState(claim: CapabilityClaim, dimension: EvidenceDimension): string {
  const record = claim.evidence;
  if (!isRecord(record)) return "not_evidenced";
  const value = record[dimension];
  return typeof value === "string" ? value : "not_evidenced";
}

function evidencedDimensions(claim: CapabilityClaim): EvidenceDimension[] {
  return EVIDENCE_DIMENSIONS.filter((dimension) => evidenceState(claim, dimension) === EVIDENCED);
}

function computeFreshness(claim: CapabilityClaim, now: Date): Freshness {
  if (typeof claim.evidenceObservedAt !== "string") return "unknown";
  const observed = Date.parse(claim.evidenceObservedAt);
  if (Number.isNaN(observed)) return "unknown";
  const bound = typeof claim.maxEvidenceAgeSeconds === "number" ? claim.maxEvidenceAgeSeconds : DEFAULT_MAX_AGE_SECONDS;
  return now.getTime() - observed > bound * 1000 ? "stale" : "fresh";
}

/**
 * Resolve one claim. Every downgrade records a reason, so the UI never has to
 * explain an absence it cannot name.
 */
export function resolveClaim(claim: CapabilityClaim, now: Date = new Date(), scope: CapabilityScope = "unknown"): CapabilityDisposition {
  const references = isRecord(claim.evidence) ? stringArray(claim.evidence.references) : [];
  const evidenced = evidencedDimensions(claim);
  const freshness = computeFreshness(claim, now);
  const base = {
    capabilityId: claim.capabilityId,
    ownerRepository: claim.ownerRepository,
    evidenceRefs: references,
    evidenceObservedAt: typeof claim.evidenceObservedAt === "string" ? claim.evidenceObservedAt : null,
    freshness,
    scope,
    bitcoinRooted: claim.bitcoinRooted === true,
    operationClasses: stringArray(claim.operationClasses)
  };

  const unavailable = (reason: string, evidence: EvidenceClass = "none"): CapabilityDisposition => ({
    ...base,
    lifecycleState: "unavailable",
    productionSupported: false,
    evidence,
    unavailableReason: reason
  });

  if (claim.aggregateOnly === true) {
    return unavailable("Aggregate-only row. A provider-wide total is not a capability.");
  }
  if (claim.custody === true) {
    return unavailable("Declares custody. The platform routes and never holds funds or keys.");
  }
  if (scope === "bitcoin-l1" && claim.bitcoinRooted !== true) {
    return unavailable("Not Bitcoin-rooted, but the manifest scope is bitcoin-l1.");
  }
  if (freshness === "stale") {
    return unavailable("Evidence is stale. It exceeded its own freshness bound, so it no longer supports a claim.");
  }
  if (evidenced.length > 0 && references.length === 0) {
    return unavailable("Claims evidence without a reference, so the claim cannot be checked.");
  }

  const evidence: EvidenceClass =
    evidenced.length === 0 ? "declaration-only" : evidenced.length === EVIDENCE_DIMENSIONS.length ? "independent-review" : "provider-manifest";

  if (claim.lifecycleState === "production-supported") {
    const missing = EVIDENCE_DIMENSIONS.filter((dimension) => !evidenced.includes(dimension));
    if (missing.length > 0) {
      return unavailable(`Claims production support without evidence for ${missing.join(", ")}.`, evidence);
    }
    if (freshness === "unknown") {
      return unavailable("Claims production support without an observation timestamp.");
    }
    return {
      ...base,
      lifecycleState: "production-supported",
      productionSupported: true,
      evidence,
      unavailableReason: ""
    };
  }

  if (claim.lifecycleState === "healthy") {
    const missing = (["implementation", "integration"] as EvidenceDimension[]).filter((dimension) => !evidenced.includes(dimension));
    if (missing.length > 0) {
      return unavailable(`Claims healthy without ${missing.join(" and ")} evidence.`, evidence);
    }
    return { ...base, lifecycleState: "healthy", productionSupported: false, evidence, unavailableReason: "Health is not production support. Independent evidence is still required." };
  }

  if (claim.lifecycleState === "configured") {
    return { ...base, lifecycleState: "configured", productionSupported: false, evidence, unavailableReason: "Configured only. No runtime registration or independent evidence has been accepted." };
  }

  if (claim.lifecycleState === "historical") {
    return { ...base, lifecycleState: "historical", productionSupported: false, evidence: "none", unavailableReason: "Owned by an archived repository. Retained as historical contract description only." };
  }

  if (claim.lifecycleState === "unavailable") {
    return unavailable("Declared unavailable by its owner.");
  }

  return { ...base, lifecycleState: "known", productionSupported: false, evidence, unavailableReason: "Known to the taxonomy only. Nothing has been configured or evidenced." };
}

/**
 * Collapse claims into dispositions. Repeated rows for the same capability become
 * one disposition, so a provider cannot turn N evidence rows into N capabilities.
 */
export function resolveClaims(claims: CapabilityClaim[], now: Date = new Date(), scope: CapabilityScope = "unknown"): {
  dispositions: CapabilityDisposition[];
  collapsedRows: number;
} {
  const byId = new Map<string, CapabilityDisposition>();
  let collapsedRows = 0;

  for (const claim of claims) {
    const disposition = resolveClaim(claim, now, scope);
    const existing = byId.get(disposition.capabilityId);
    if (!existing) {
      byId.set(disposition.capabilityId, disposition);
      continue;
    }
    collapsedRows++;
    // A repeated claim never strengthens the first one. Keep the weaker state so a
    // duplicate cannot upgrade an unevidenced capability.
    const weaker = rank(disposition.lifecycleState) <= rank(existing.lifecycleState) ? disposition : existing;
    byId.set(disposition.capabilityId, {
      ...weaker,
      unavailableReason:
        weaker.unavailableReason || `${collapsedRows + 1} rows collapsed into one capability; row count is not a capability count.`
    });
  }

  const dispositions = Array.from(byId.values()).sort((a, b) => {
    const byState = rank(a.lifecycleState) - rank(b.lifecycleState);
    return byState !== 0 ? byState : a.capabilityId.localeCompare(b.capabilityId);
  });

  return { dispositions, collapsedRows };
}

/** Higher rank is a stronger claim. Used to keep the weaker of two duplicates. */
function rank(state: CapabilityLifecycleState): number {
  return LIFECYCLE_ORDER.indexOf(state) === -1 ? 0 : LIFECYCLE_ORDER.length - LIFECYCLE_ORDER.indexOf(state);
}

export type CapabilitySummary = {
  total: number;
  productionSupported: number;
  byState: Record<CapabilityLifecycleState, number>;
  /** Distinct Bitcoin-rooted capabilities. Never a row count. */
  bitcoinRooted: number;
  universalChain: number;
  stale: number;
  collapsedRows: number;
};

export function summarise(dispositions: CapabilityDisposition[], collapsedRows = 0): CapabilitySummary {
  const byState = Object.fromEntries(
    (["production-supported", "healthy", "configured", "known", "unavailable", "historical"] as CapabilityLifecycleState[]).map((state) => [state, 0])
  ) as Record<CapabilityLifecycleState, number>;

  let productionSupported = 0;
  let bitcoinRooted = 0;
  let universalChain = 0;
  let stale = 0;

  for (const disposition of dispositions) {
    byState[disposition.lifecycleState] += 1;
    if (disposition.productionSupported) productionSupported += 1;
    if (disposition.bitcoinRooted) bitcoinRooted += 1;
    else universalChain += 1;
    if (disposition.freshness === "stale") stale += 1;
  }

  return { total: dispositions.length, productionSupported, byState, bitcoinRooted, universalChain, stale, collapsedRows };
}

export function groupByState(dispositions: CapabilityDisposition[]): Array<{ state: CapabilityLifecycleState; label: string; dispositions: CapabilityDisposition[] }> {
  return LIFECYCLE_ORDER.map((state) => ({
    state,
    label: LIFECYCLE_LABEL[state],
    dispositions: dispositions.filter((disposition) => disposition.lifecycleState === state)
  })).filter((group) => group.dispositions.length > 0);
}

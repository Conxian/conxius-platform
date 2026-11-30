import { describe, expect, it } from "vitest";
import {
  type CapabilityClaim,
  type EvidenceDimension,
  EVIDENCE_DIMENSIONS,
  groupByState,
  resolveClaim,
  resolveClaims,
  summarise
} from "../lib/capability-disposition";

const NOW = new Date("2026-11-29T12:00:00Z");
const OBSERVED = "2026-11-29T11:00:00Z";
const OWNER = "Conxian/conxian-gateway";

function fullyEvidenced(): NonNullable<CapabilityClaim["evidence"]> {
  const record = { references: ["https://example.invalid/CAPABILITIES.md"] } as NonNullable<CapabilityClaim["evidence"]>;
  for (const dimension of EVIDENCE_DIMENSIONS) record[dimension] = "evidenced";
  return record;
}

function claim(overrides: Partial<CapabilityClaim> = {}): CapabilityClaim {
  return {
    capabilityId: "gateway.route.execute",
    ownerRepository: OWNER,
    lifecycleState: "known",
    operationClasses: ["route"],
    bitcoinRooted: true,
    aggregateOnly: false,
    custody: false,
    evidenceObservedAt: OBSERVED,
    maxEvidenceAgeSeconds: 604800,
    evidence: { references: [] },
    ...overrides
  };
}

describe("resolveClaim lifecycle states", () => {
  it("promotes to production-supported only when every dimension is evidenced", () => {
    const disposition = resolveClaim(claim({ lifecycleState: "production-supported", evidence: fullyEvidenced() }), NOW);
    expect(disposition.lifecycleState).toBe("production-supported");
    expect(disposition.productionSupported).toBe(true);
    expect(disposition.unavailableReason).toBe("");
    expect(disposition.evidence).toBe("independent-review");
  });

  it.each(EVIDENCE_DIMENSIONS)("refuses production support when %s evidence is missing", (missing: EvidenceDimension) => {
    const evidence = fullyEvidenced();
    evidence[missing] = "not_evidenced";
    const disposition = resolveClaim(claim({ lifecycleState: "production-supported", evidence }), NOW);
    expect(disposition.productionSupported).toBe(false);
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toContain(missing);
  });

  it("refuses production support without an observation timestamp", () => {
    const disposition = resolveClaim(
      claim({ lifecycleState: "production-supported", evidence: fullyEvidenced(), evidenceObservedAt: undefined }),
      NOW
    );
    expect(disposition.productionSupported).toBe(false);
    expect(disposition.freshness).toBe("unknown");
  });

  it("keeps healthy distinct from production support", () => {
    const disposition = resolveClaim(
      claim({
        lifecycleState: "healthy",
        evidence: { implementation: "evidenced", integration: "evidenced", references: ["docs/HEALTH.md"] }
      }),
      NOW
    );
    expect(disposition.lifecycleState).toBe("healthy");
    expect(disposition.productionSupported).toBe(false);
    expect(disposition.unavailableReason).toMatch(/Health is not production support/);
  });

  it("refuses healthy without integration evidence", () => {
    const disposition = resolveClaim(
      claim({ lifecycleState: "healthy", evidence: { implementation: "evidenced", references: ["docs/HEALTH.md"] } }),
      NOW
    );
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toContain("integration");
  });

  it("reports configured without implying runtime health", () => {
    const disposition = resolveClaim(claim({ lifecycleState: "configured" }), NOW);
    expect(disposition.lifecycleState).toBe("configured");
    expect(disposition.productionSupported).toBe(false);
  });

  it("defaults an unknown or absent state to known", () => {
    expect(resolveClaim(claim({ lifecycleState: "known" }), NOW).lifecycleState).toBe("known");
    expect(resolveClaim(claim({ lifecycleState: "made-up" }), NOW).lifecycleState).toBe("known");
  });

  it("marks historical entries as archived without evidence", () => {
    const disposition = resolveClaim(claim({ lifecycleState: "historical" }), NOW);
    expect(disposition.lifecycleState).toBe("historical");
    expect(disposition.evidence).toBe("none");
    expect(disposition.productionSupported).toBe(false);
  });
});

describe("fail-closed refusals", () => {
  it("refuses aggregate-only rows", () => {
    const disposition = resolveClaim(claim({ aggregateOnly: true, lifecycleState: "production-supported", evidence: fullyEvidenced() }), NOW);
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toMatch(/Aggregate-only/);
  });

  it("refuses custody declarations", () => {
    const disposition = resolveClaim(claim({ custody: true, lifecycleState: "production-supported", evidence: fullyEvidenced() }), NOW);
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toMatch(/custody/);
  });

  it("refuses stale evidence even when fully evidenced", () => {
    const disposition = resolveClaim(
      claim({ lifecycleState: "production-supported", evidence: fullyEvidenced(), evidenceObservedAt: "2026-01-01T00:00:00Z" }),
      NOW
    );
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.freshness).toBe("stale");
    expect(disposition.unavailableReason).toMatch(/stale/);
  });

  it("refuses evidence without a reference", () => {
    const evidence = fullyEvidenced();
    evidence.references = [];
    const disposition = resolveClaim(claim({ lifecycleState: "production-supported", evidence }), NOW);
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toMatch(/without a reference/);
  });

  it("refuses a non-Bitcoin-rooted claim under bitcoin-l1 scope", () => {
    const disposition = resolveClaim(claim({ bitcoinRooted: false, lifecycleState: "production-supported", evidence: fullyEvidenced() }), NOW, "bitcoin-l1");
    expect(disposition.lifecycleState).toBe("unavailable");
    expect(disposition.unavailableReason).toMatch(/bitcoin-l1/);
  });

  it("accepts a non-Bitcoin-rooted claim under universal-chain scope", () => {
    const disposition = resolveClaim(claim({ bitcoinRooted: false, lifecycleState: "configured" }), NOW, "universal-chain");
    expect(disposition.lifecycleState).toBe("configured");
    expect(disposition.scope).toBe("universal-chain");
  });
});

describe("row count is never a capability count", () => {
  it("collapses 70 evidence rows into 70 capabilities only if the ids differ", () => {
    const rows = Array.from({ length: 70 }, (_, index) => claim({ capabilityId: `gateway.adapter-${index}.route` }));
    const { dispositions, collapsedRows } = resolveClaims(rows, NOW);
    expect(dispositions).toHaveLength(70);
    expect(collapsedRows).toBe(0);
    expect(new Set(dispositions.map((entry) => entry.capabilityId)).size).toBe(70);
  });

  it("collapses repeated rows for the same capability into one", () => {
    const rows = Array.from({ length: 70 }, () => claim({ capabilityId: "gateway.route.execute" }));
    const { dispositions, collapsedRows } = resolveClaims(rows, NOW);
    expect(dispositions).toHaveLength(1);
    expect(collapsedRows).toBe(69);
    expect(summarise(dispositions, collapsedRows).total).toBe(1);
  });

  it("never lets a duplicate upgrade the weaker claim", () => {
    const unevidenced = claim({ lifecycleState: "known" });
    const evidenced = claim({ lifecycleState: "production-supported", evidence: fullyEvidenced() });
    const { dispositions } = resolveClaims([evidenced, unevidenced], NOW);
    expect(dispositions).toHaveLength(1);
    expect(dispositions[0].productionSupported).toBe(false);
    expect(dispositions[0].lifecycleState).toBe("known");
  });

  it("orders duplicates deterministically regardless of input order", () => {
    const strong = claim({ lifecycleState: "production-supported", evidence: fullyEvidenced() });
    const weak = claim({ lifecycleState: "known" });
    const first = resolveClaims([strong, weak], NOW).dispositions[0];
    const second = resolveClaims([weak, strong], NOW).dispositions[0];
    expect(first.lifecycleState).toBe(second.lifecycleState);
  });
});

describe("summarise", () => {
  it("counts distinct capabilities per state and rooting", () => {
    const rows = [
      claim({ capabilityId: "a.route", lifecycleState: "production-supported", evidence: fullyEvidenced() }),
      claim({ capabilityId: "b.route", lifecycleState: "known" }),
      claim({ capabilityId: "c.route", lifecycleState: "configured", bitcoinRooted: false }),
      claim({ capabilityId: "d.route", lifecycleState: "historical" })
    ];
    const { dispositions } = resolveClaims(rows, NOW);
    const summary = summarise(dispositions);

    expect(summary.total).toBe(4);
    expect(summary.productionSupported).toBe(1);
    expect(summary.byState["known"]).toBe(1);
    expect(summary.byState["configured"]).toBe(1);
    expect(summary.byState["historical"]).toBe(1);
    expect(summary.bitcoinRooted).toBe(3);
    expect(summary.universalChain).toBe(1);
  });

  it("reports zero production support for an empty claim set", () => {
    const summary = summarise([]);
    expect(summary.total).toBe(0);
    expect(summary.productionSupported).toBe(0);
  });
});

describe("groupByState", () => {
  it("renders the four lifecycle states separately, strongest first", () => {
    const rows = [
      claim({ capabilityId: "known.route", lifecycleState: "known" }),
      claim({ capabilityId: "configured.route", lifecycleState: "configured" }),
      claim({ capabilityId: "healthy.route", lifecycleState: "healthy", evidence: { implementation: "evidenced", integration: "evidenced", references: ["docs/H.md"] } }),
      claim({ capabilityId: "prod.route", lifecycleState: "production-supported", evidence: fullyEvidenced() })
    ];
    const groups = groupByState(resolveClaims(rows, NOW).dispositions);
    expect(groups.map((group) => group.state)).toEqual(["production-supported", "healthy", "configured", "known"]);
    expect(groups.every((group) => group.dispositions.length > 0)).toBe(true);
  });

  it("omits states with no capabilities", () => {
    const groups = groupByState(resolveClaims([claim({ lifecycleState: "known" })], NOW).dispositions);
    expect(groups.map((group) => group.state)).toEqual(["known"]);
  });
});

import { describe, expect, it } from "vitest";
import { loadCapabilityRegistry, registryToClaims } from "../lib/capability-registry";
import { groupByState, resolveClaims, summarise } from "../lib/capability-disposition";

const NOW = new Date("2026-11-29T12:00:00Z");

function registry(capabilities: unknown[], extra: Record<string, unknown> = {}) {
  return {
    title: "Conxian Capability Registry",
    registryStatus: { scope: "bitcoin-l1", productionSupportedCount: 0 },
    capabilities,
    ...extra
  };
}

function record(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    name: id,
    owner: "platform",
    description: "declared",
    sideEffectClass: "read",
    lastUpdated: "2026-11-29T10:00:00Z",
    disposition: {
      lifecycleState: "known",
      ownerRepository: "Conxian/conxius-platform",
      productionSupported: false,
      evidence: "declaration-only",
      evidenceRefs: [],
      bitcoinRooted: true,
      note: "declared only",
      ...overrides
    }
  };
}

describe("registryToClaims", () => {
  it("namespaces capability ids by owning repository", () => {
    const mapping = registryToClaims(
      registry([record("deploy-orchestrate"), record("deploy-chain", { ownerRepository: "Conxian/conxian-gateway", lifecycleState: "historical" })])
    );
    expect(mapping.claims.map((claim) => claim.capabilityId)).toEqual([
      "conxius-platform.deploy-orchestrate",
      "conxian-gateway.deploy-chain"
    ]);
  });

  it("carries the declared scope and rooting", () => {
    const mapping = registryToClaims(registry([record("a"), record("b", { bitcoinRooted: false })]));
    expect(mapping.scope).toBe("bitcoin-l1");
    expect(mapping.claims[0].bitcoinRooted).toBe(true);
    expect(mapping.claims[1].bitcoinRooted).toBe(false);
  });

  it("never marks a registry declaration as evidenced", () => {
    const mapping = registryToClaims(registry([record("a")]));
    expect(mapping.claims[0].evidence?.api).toBeUndefined();
    expect(mapping.claims[0].evidence?.references).toEqual([]);
  });

  it("rejects records without a usable disposition instead of defaulting them", () => {
    const mapping = registryToClaims(
      registry([
        record("ok"),
        { id: "no-disposition", owner: "platform", sideEffectClass: "read" },
        record("bad-owner", { ownerRepository: "not-a-repo" }),
        record("bad-evidence", { evidence: "wishful-thinking" }),
        { id: "", disposition: {} }
      ])
    );
    expect(mapping.claims).toHaveLength(1);
    expect(mapping.rejected.map((entry) => entry.id).sort()).toEqual(["<unnamed>", "bad-evidence", "bad-owner", "no-disposition"]);
  });

  it("rejects a non-object registry rather than returning an empty success", () => {
    const mapping = registryToClaims(null);
    expect(mapping.claims).toEqual([]);
    expect(mapping.rejected).toHaveLength(1);
  });

  it("maps side-effect class to operation classes", () => {
    const mapping = registryToClaims(registry([record("r", {}, ), { ...record("w"), sideEffectClass: "write" }]));
    expect(mapping.claims[0].operationClasses).toEqual(["read"]);
    expect(mapping.claims[1].operationClasses).toEqual(["write"]);
  });
});

describe("checked-in registry resolves fail closed", () => {
  const checkedIn = {
    title: "Conxian Capability Registry",
    registryStatus: { scope: "bitcoin-l1", productionSupportedCount: 0 },
    capabilities: [
      record("deploy-orchestrate"),
      record("deploy-chain", { ownerRepository: "Conxian/conxian-gateway", lifecycleState: "historical", evidence: "none" }),
      record("market-swap", { ownerRepository: "Conxian/conxian_market", lifecycleState: "unavailable", evidence: "none", bitcoinRooted: false })
    ]
  };

  it("reports zero production-supported capabilities", () => {
    const mapping = registryToClaims(checkedIn);
    const summary = summarise(resolveClaims(mapping.claims, NOW, mapping.scope).dispositions);
    expect(summary.productionSupported).toBe(0);
    expect(summary.total).toBe(3);
  });

  it("separates the four lifecycle states for display", () => {
    const mapping = registryToClaims(checkedIn);
    const groups = groupByState(resolveClaims(mapping.claims, NOW, mapping.scope).dispositions);
    expect(groups.map((group) => group.state)).toEqual(["known", "unavailable", "historical"]);
  });

  it("makes the Bitcoin-rooted boundary visible", () => {
    const mapping = registryToClaims(checkedIn);
    const summary = summarise(resolveClaims(mapping.claims, NOW, mapping.scope).dispositions);
    expect(summary.bitcoinRooted).toBe(2);
    expect(summary.universalChain).toBe(1);
  });
});

describe("loadCapabilityRegistry fails closed", () => {
  it("reports unavailable, not empty, when no registry can be read", () => {
    const load = loadCapabilityRegistry("/nonexistent-capability-root");
    expect(load.state).toBe("unavailable");
    if (load.state !== "unavailable") throw new Error("expected unavailable");
    expect(load.detail).toMatch(/unavailable, not empty/i);
    expect(load.detail).toMatch(/attempted/);
  });

  it("loads the checked-in registry from the repository", () => {
    const load = loadCapabilityRegistry(process.cwd());
    expect(load.state).toBe("loaded");
    if (load.state !== "loaded") throw new Error("expected loaded");
    const mapping = registryToClaims(load.registry);
    expect(mapping.claims.length).toBeGreaterThan(0);
    expect(mapping.rejected).toEqual([]);
    expect(mapping.scope).toBe("bitcoin-l1");
  });

  it("resolves the checked-in registry to zero production-supported capabilities", () => {
    const load = loadCapabilityRegistry(process.cwd());
    if (load.state !== "loaded") throw new Error("expected loaded");
    const mapping = registryToClaims(load.registry);
    const summary = summarise(resolveClaims(mapping.claims, new Date("2026-11-29T12:00:00Z"), mapping.scope).dispositions);
    expect(summary.productionSupported).toBe(0);
    expect(summary.total).toBe(mapping.claims.length);
  });
});

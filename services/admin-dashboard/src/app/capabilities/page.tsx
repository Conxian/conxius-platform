import { groupByState, resolveClaims, summarise, type CapabilityLifecycleState } from "../../lib/capability-disposition";
import { loadCapabilityRegistry, registryToClaims } from "../../lib/capability-registry";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Capabilities | Conxian Admin",
  description: "Declared, configured, healthy, and production-supported provider capabilities, with evidence stated or absence named."
};

const STATE_CLASS: Record<CapabilityLifecycleState, string> = {
  "production-supported": "status-reachable",
  healthy: "status-rate-limited",
  configured: "status-degraded",
  known: "status-not-configured",
  unavailable: "status-unavailable",
  historical: "status-not-configured"
};

const STATE_MEANING: Record<CapabilityLifecycleState, string> = {
  "production-supported": "Every evidence dimension is independently evidenced, with references, and the evidence is fresh.",
  healthy: "The provider reports runtime registration. Health is not production support.",
  configured: "The platform holds a binding. Nothing has been observed running.",
  known: "Present in the provider taxonomy only.",
  unavailable: "Refused. The reason is stated per capability.",
  historical: "Owned by an archived repository. Historical description only."
};

export default function CapabilitiesPage() {
  const load = loadCapabilityRegistry();

  if (load.state === "unavailable") {
    return (
      <main className="settings-page status-page">
        <header className="settings-header">
          <p className="eyebrow">Capability lifecycle</p>
          <h1>Platform capabilities</h1>
          <p className="settings-intro">
            Declared, configured, healthy, and production-supported capabilities are shown separately, with the
            evidence for each claim or the reason it is refused.
          </p>
        </header>
        <section className="settings-panel" aria-labelledby="registry-unavailable">
          <div className="settings-panel-heading">
            <div>
              <p className="eyebrow">Fail closed</p>
              <h2 id="registry-unavailable">Capability registry unavailable</h2>
            </div>
            <span className="status-badge status-unavailable">Unavailable</span>
          </div>
          <p>{load.detail}</p>
          <p>
            This is not an empty capability set. The registry could not be read, so no capability can be displayed
            and none may be assumed.
          </p>
        </section>
      </main>
    );
  }

  const mapping = registryToClaims(load.registry);
  const { dispositions, collapsedRows } = resolveClaims(mapping.claims, new Date(), mapping.scope);
  const summary = summarise(dispositions, collapsedRows);
  const groups = groupByState(dispositions);

  return (
    <main className="settings-page status-page">
      <header className="settings-header">
        <p className="eyebrow">Capability lifecycle · {mapping.registryTitle || "registry"}</p>
        <h1>Platform capabilities</h1>
        <p className="settings-intro">
          Declared, configured, healthy, and production-supported capabilities are shown separately. A record&apos;s
          presence is never evidence that it works, and nothing is production-supported without independent evidence.
        </p>
      </header>

      <section className="status-hero" aria-labelledby="capability-summary">
        <div>
          <p className="eyebrow">Current posture</p>
          <h2 id="capability-summary">{summary.total} capabilities declared</h2>
          <p>
            Scope <strong>{mapping.scope}</strong>. Bitcoin-rooted and universal-chain capabilities are counted
            separately.{" "}
            {collapsedRows > 0
              ? `${collapsedRows} repeated row(s) were collapsed, because a row count is not a capability count.`
              : "No repeated rows were collapsed."}
          </p>
          <div className="status-links">
            <a href="/services">Service catalog</a>
            <a href="/connections">Connection contracts</a>
            <a href="/status">Platform status</a>
          </div>
        </div>
        <div className="status-summary" aria-label="Capability summary">
          <div><strong>{summary.productionSupported}</strong><span>production supported</span></div>
          <div><strong>{summary.bitcoinRooted}</strong><span>Bitcoin-rooted</span></div>
          <div><strong>{summary.universalChain}</strong><span>universal-chain</span></div>
          <div><strong>{summary.stale}</strong><span>stale evidence</span></div>
        </div>
      </section>

      {mapping.rejected.length > 0 ? (
        <section className="settings-panel" aria-labelledby="rejected-title">
          <div className="settings-panel-heading">
            <div>
              <p className="eyebrow">Refused before display</p>
              <h2 id="rejected-title">Rejected registry records</h2>
            </div>
            <span className="inventory-count">{mapping.rejected.length}</span>
          </div>
          <div className="connection-list">
            {mapping.rejected.map((entry) => (
              <article className="connection-row" key={`${entry.id}-${entry.reason}`}>
                <div><h3>{entry.id}</h3><p>{entry.reason}</p></div>
                <div className="connection-meta"><span className="status-badge status-unavailable">Rejected</span></div>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      {groups.map((group) => (
        <section className="settings-panel" key={group.state} aria-labelledby={`group-${group.state}`}>
          <div className="settings-panel-heading">
            <div>
              <p className="eyebrow">{group.label}</p>
              <h2 id={`group-${group.state}`}>
                {group.dispositions.length} {group.dispositions.length === 1 ? "capability" : "capabilities"}
              </h2>
              <p>{STATE_MEANING[group.state]}</p>
            </div>
            <span className={`status-badge ${STATE_CLASS[group.state]}`}>{group.label}</span>
          </div>
          <div className="connection-list">
            {group.dispositions.map((disposition) => (
              <article className="connection-row" key={disposition.capabilityId}>
                <div>
                  <h3>{disposition.capabilityId}</h3>
                  <p>
                    Owner <strong>{disposition.ownerRepository}</strong> · operations{" "}
                    {disposition.operationClasses.length > 0 ? disposition.operationClasses.join(", ") : "unstated"} ·{" "}
                    {disposition.bitcoinRooted ? "Bitcoin-rooted" : "universal-chain"}
                  </p>
                  <p>
                    {disposition.unavailableReason
                      ? disposition.unavailableReason
                      : "Independent evidence accepted for every dimension."}
                  </p>
                  <p>
                    {disposition.evidenceRefs.length > 0
                      ? `Evidence: ${disposition.evidenceRefs.join(", ")}`
                      : "Evidence references: none"}
                  </p>
                </div>
                <div className="connection-meta">
                  <span>{disposition.evidence}</span>
                  <span>{disposition.evidenceObservedAt ?? "never observed"}</span>
                  <span
                    className={`status-badge ${
                      disposition.freshness === "fresh"
                        ? "status-reachable"
                        : disposition.freshness === "stale"
                          ? "status-unavailable"
                          : "status-not-configured"
                    }`}
                  >
                    {disposition.freshness}
                  </span>
                </div>
              </article>
            ))}
          </div>
        </section>
      ))}

      <section className="settings-panel settings-guidance" aria-labelledby="capability-boundary">
        <p className="eyebrow">Platform boundary</p>
        <h2 id="capability-boundary">What this page can and cannot prove</h2>
        <p>
          The platform can show what a provider has declared and whether the declaration carries bound, fresh,
          independently evidenced support. It cannot authenticate a provider signature, verify that a reference
          supports its claim, or authorize an operation. Those are provider-owned and require independent acceptance.
        </p>
        <p>
          Prototype code and unit tests are not provider evidence. Nothing here authorizes signing, custody, routing
          side effects, or deployment.
        </p>
      </section>
    </main>
  );
}

export { CapabilitiesPage };

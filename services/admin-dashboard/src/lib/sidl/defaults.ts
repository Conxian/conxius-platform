import type { CartMandate, FrontendEntry, OperatorEntry, SidlProposal } from "./types";

/**
 * No proposal is seeded. The platform relays governance actions to a configured provider
 * and never authors a proposal, because a platform-owned proposal would assert policy
 * authority the platform does not hold.
 */
export const DEFAULT_SIDL_PROPOSALS: Record<string, SidlProposal> = {};

export const DEFAULT_CART_MANDATES: Record<string, CartMandate> = {
  "sbtc-yield-frame": {
    id: "sbtc-yield-frame",
    title: "SIDL: sBTC yield frame unlock",
    items: [
      {
        sku: "sbtc-frame-unlock-24h",
        name: "sBTC yield monitoring unlock (24h)",
        quantity: 1,
        unitUsd: "0.10",
      },
    ],
    totalUsd: "0.10",
    createdAtIso: "2026-04-01T00:00:00.000Z",
  },
};

export const DEFAULT_OPERATORS: Record<string, OperatorEntry> = {
  "op-frontend-host-1": {
    id: "op-frontend-host-1",
    name: "Conxian Labs",
    role: "frontend-host",
    service: "Admin Dashboard Hosting",
    description: "Primary frontend host operator responsible for serving the Conxian admin dashboard and Farcaster frame endpoints.",
    recognizedBy: "governance-prop-42",
    recognizedAtIso: "2026-04-01T00:00:00.000Z",
    status: "active",
    contact: "ops@conxian-labs.io",
  },
  "op-delegate-alice": {
    id: "op-delegate-alice",
    name: "Alice (Community Delegate)",
    role: "delegate",
    service: "Governance Delegation",
    description: "Elected community delegate holding 12,500 delegated votes. Represents retail stakers in governance proposals.",
    recognizedBy: "governance-prop-58",
    recognizedAtIso: "2026-05-15T00:00:00.000Z",
    status: "active",
  },
  "op-maintainer-bob": {
    id: "op-maintainer-bob",
    name: "Bob (Core Maintainer)",
    role: "maintainer",
    service: "Conxian Nexus Adapter Maintenance",
    description: "Maintains Citrea and Strata rollup adapters in the conxian-nexus Python package. Reviews and merges adapter PRs.",
    recognizedBy: "governance-prop-71",
    recognizedAtIso: "2026-06-01T00:00:00.000Z",
    status: "active",
    contact: "bob@conxian-dev.io",
  },
  "op-steward-carol": {
    id: "op-steward-carol",
    name: "Carol (Community Steward)",
    role: "steward",
    service: "Community Stewardship & Onboarding",
    description: "Community steward responsible for onboarding new contributors, running contributor calls, and managing the self-launch coordinator program.",
    recognizedBy: "governance-prop-89",
    recognizedAtIso: "2026-06-20T00:00:00.000Z",
    status: "active",
    contact: "carol@conxian-community.io",
  },
};

export const DEFAULT_FRONTENDS: Record<string, FrontendEntry> = {
  "frontend-canonical-admin": {
    id: "frontend-canonical-admin",
    name: "Conxian Admin Dashboard",
    url: "https://admin.conxian-labs.com",
    label: "canonical",
    status: "active",
    description: "The canonical Conxian administrative interface maintained by Conxian Labs. Serves as the primary governance, treasury, and monitoring surface for the protocol.",
    operatorId: "op-frontend-host-1",
    operatorName: "Conxian Labs",
    recognizedBy: "governance-prop-42",
    recognizedAtIso: "2026-04-01T00:00:00.000Z",
    tier: "primary",
  },
  "frontend-canonical-app": {
    id: "frontend-canonical-app",
    name: "Conxian dApp",
    url: "https://app.conxian-labs.com",
    label: "canonical",
    status: "active",
    description: "The canonical Conxian decentralized application for swaps, liquidity pools, vault management, and Stacks wallet integration.",
    operatorId: "op-frontend-host-1",
    operatorName: "Conxian Labs",
    recognizedBy: "governance-prop-42",
    recognizedAtIso: "2026-04-01T00:00:00.000Z",
    tier: "primary",
  },
  "frontend-community-eu": {
    id: "frontend-community-eu",
    name: "Community Dashboard EU",
    url: "https://eu.conxian-community.io",
    label: "community-hosted",
    status: "active",
    description: "A community-hosted administrative dashboard serving European region users with GDPR-compliant infrastructure and localized governance participation.",
    operatorId: "op-frontend-host-eu",
    operatorName: "EU Community Collective",
    recognizedBy: "governance-prop-95",
    recognizedAtIso: "2026-06-15T00:00:00.000Z",
    tier: "secondary",
  },
  "frontend-community-apac": {
    id: "frontend-community-apac",
    name: "Conxian Explorer APAC",
    url: "https://apac.conxian-explorer.io",
    label: "community-hosted",
    status: "pending-governance-review",
    description: "A community-proposed block explorer and analytics frontend targeting the APAC region. Pending governance ratification for official recognition.",
    operatorId: "op-frontend-host-apac",
    operatorName: "APAC Explorer Guild",
    recognizedBy: "governance-prop-102",
    recognizedAtIso: "2026-07-01T00:00:00.000Z",
    tier: "community",
  },
};

import type { CartMandate, FrontendEntry, OperatorEntry, SidlProposal } from "./types";

/**
 * Nothing governance-shaped is seeded. The platform relays governance actions to a configured
 * provider and never authors one: a platform-owned proposal, a recognised operator or a
 * recognised frontend would each assert policy authority the platform does not hold.
 */
export const DEFAULT_SIDL_PROPOSALS: Record<string, SidlProposal> = {};
export const DEFAULT_OPERATORS: Record<string, OperatorEntry> = {};
export const DEFAULT_FRONTENDS: Record<string, FrontendEntry> = {};
export const DEFAULT_CART_MANDATES: Record<string, CartMandate> = {};

/**
 * The sBTC frame cart is a demo fixture, not a mandate that was ever created. It stays off
 * unless CONXIAN_SIDL_DEMO_CART=1, and its timestamp is computed rather than typed so it
 * cannot assert a creation date on which nothing happened.
 */
export function demoCartMandates(now: Date = new Date()): Record<string, CartMandate> {
  if (process.env.CONXIAN_SIDL_DEMO_CART !== "1") return {};

  return {
    "sbtc-yield-frame": {
      id: "sbtc-yield-frame",
      title: "SIDL: sBTC yield frame unlock (demo fixture)",
      items: [
        {
          sku: "sbtc-frame-unlock-24h",
          name: "sBTC yield monitoring unlock (24h)",
          quantity: 1,
          unitUsd: "0.10",
        },
      ],
      totalUsd: "0.10",
      createdAtIso: now.toISOString(),
    },
  };
}

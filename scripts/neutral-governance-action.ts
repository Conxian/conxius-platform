/**
 * Neutral governance action evaluation.
 *
 * The schema in `platform/neutral-governance-action.schema.json` constrains shape. This
 * module applies the rules a schema cannot express: replay, expiry, and the binding
 * requirement that a final record carries both an anchor and a signature.
 *
 * The platform transports governance actions and displays provider evidence. It never
 * computes voting power, applies a quorum default, or executes a proposal.
 */

export type GovernanceSelection = {
  kind: "single-choice" | "weighted" | "approval" | "abstain";
  options: string[];
  weights?: number[];
};

export type GovernanceAnchor = { family: string; height: number; blockHash?: string };

export type GovernanceSignature = { algorithm: string; keyId: string; value: string };

export type GovernanceAction = {
  schemaVersion: "governance-action/v1";
  actionId: string;
  domain: string;
  actor: { id: string; keyId: string };
  provider: { id: string; capabilityId: string };
  proposalDigest: string;
  selection: GovernanceSelection;
  weightSource: string;
  nonce: string;
  expiresAt: string;
  idempotencyKey: string;
  binding: boolean;
  anchor?: GovernanceAnchor;
  signature?: GovernanceSignature;
};

export type GovernanceActionOutcome =
  | { state: "accepted"; actionId: string; binding: boolean; anchoredAt: GovernanceAnchor | null }
  | { state: "rejected"; reason: string };

export type EvaluateInput = {
  action: GovernanceAction;
  /** Nonces already accepted for this actor and provider. */
  seenNonces?: Iterable<string>;
  now?: Date;
};

/**
 * Order is deliberate: structural preconditions first, then time, then replay. A caller
 * therefore never sees "replayed" for an action that was never well formed.
 */
export function evaluateGovernanceAction(input: EvaluateInput): GovernanceActionOutcome {
  const { action, seenNonces, now = new Date() } = input;

  if (action.binding && !action.anchor) {
    return { state: "rejected", reason: "a binding action requires an anchor" };
  }
  if (action.binding && !action.signature) {
    return { state: "rejected", reason: "a binding action requires a signature" };
  }
  if (!action.weightSource.trim()) {
    return { state: "rejected", reason: "weightSource is required; the platform holds no default" };
  }
  if (action.selection.kind === "weighted" && !action.selection.weights) {
    return { state: "rejected", reason: "weighted selection requires weights" };
  }
  if (action.selection.weights && action.selection.weights.length !== action.selection.options.length) {
    return { state: "rejected", reason: "weights must align with options" };
  }

  const expiresAt = Date.parse(action.expiresAt);
  if (Number.isNaN(expiresAt)) {
    return { state: "rejected", reason: "expiresAt is not a valid timestamp" };
  }
  if (expiresAt <= now.getTime()) {
    return { state: "rejected", reason: "action expired" };
  }

  if (seenNonces) {
    for (const nonce of seenNonces) {
      if (nonce === action.nonce) {
        return { state: "rejected", reason: "nonce replayed" };
      }
    }
  }

  return {
    state: "accepted",
    actionId: action.actionId,
    binding: action.binding,
    anchoredAt: action.anchor ?? null
  };
}

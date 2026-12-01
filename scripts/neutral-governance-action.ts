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

import { createPublicKey, verify as cryptoVerify, type KeyObject } from "node:crypto";

export type GovernanceSelection = {
  kind: "single-choice" | "weighted" | "approval" | "abstain";
  options: string[];
  weights?: number[];
};

export type GovernanceAnchor = { family: string; height: number; blockHash?: string };

export type GovernanceSignature = { algorithm: string; keyId: string; value: string };

export type SignatureAlgorithm = "ed25519" | "secp256k1";

export type TrustRoot = {
  algorithm: SignatureAlgorithm;
  /** base64 SPKI DER (SubjectPublicKeyInfo). */
  publicKey: string;
  providerId?: string;
  validFrom?: string;
  validTo?: string;
  revoked?: boolean;
};

export type Keyring = Record<string, TrustRoot>;

export type SignatureVerification = { ok: true } | { ok: false; reason: string };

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
  /** Public keys by keyId, supplied out of band. Required to verify a binding action. */
  keyring?: Keyring;
};

export const GOVERNANCE_ACTION_DOMAIN = "conxian.governance-action.v1";

/**
 * Recorded anchor families (owner decision, #1712 Decision 2). Both are Bitcoin-referencing;
 * a Stacks burn-block height commits to a Bitcoin block (PoX), so the two families differ by
 * commitment path and depth, never by "strength". The platform enforces that a family is
 * recognized; the confirmation *depth* is client-owned policy, not a platform default.
 */
export const ANCHOR_FAMILIES = ["stacks-burn", "bitcoin-l1"] as const;
export type AnchorFamily = (typeof ANCHOR_FAMILIES)[number];

/** Recorded minimum confirmations per family (#1712 Decision 2). Informational — the platform
 * does not enforce depth; a client's governance provider does. */
export const REQUIRED_CONFIRMATIONS: Record<AnchorFamily, number> = {
  "stacks-burn": 1,
  "bitcoin-l1": 6
};

/** Recorded staleness windows in seconds (#1712 Decision 2). */
export const STALENESS_SECONDS = {
  onchainRead: 1_800,
  offchainRead: 3_600,
  bindingAnchorAge: 21_600,
  priceOracle: 3_600
} as const;

/** JCS-shaped canonical JSON: object keys sorted lexicographically, no insignificant whitespace. */
function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) {
    return "[" + value.map((item) => canonicalJson(item)).join(",") + "]";
  }
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    const keys = Object.keys(record).sort();
    const parts: string[] = [];
    for (const key of keys) {
      const item = record[key];
      if (item !== undefined) {
        parts.push(JSON.stringify(key) + ":" + canonicalJson(item));
      }
    }
    return "{" + parts.join(",") + "}";
  }
  return JSON.stringify(value);
}

/**
 * The exact bytes a signature commits to: the action without `signature`, canonicalised, and
 * prefixed by a domain separator so a governance signature cannot be replayed as another
 * signed document.
 */
export function canonicalGovernancePayload(action: GovernanceAction): Buffer {
  const { signature: _signature, ...unsigned } = action;
  return Buffer.from(GOVERNANCE_ACTION_DOMAIN + "\n" + canonicalJson(unsigned), "utf8");
}

function toSpkiKey(publicKeyBase64: string): KeyObject {
  return createPublicKey({
    key: Buffer.from(publicKeyBase64, "base64"),
    format: "der",
    type: "spki"
  });
}

/**
 * Verify a governance action signature against a caller-supplied keyring of public keys.
 * Fail-closed: an unknown keyId, a revoked or not-yet-valid key, a mismatched or unsupported
 * algorithm, malformed material, or a signature that does not verify all reject with a named reason.
 */
export function verifyGovernanceSignature(action: GovernanceAction, keyring: Keyring): SignatureVerification {
  const signature = action.signature;
  if (!signature) {
    return { ok: false, reason: "no signature present" };
  }
  const { algorithm, keyId, value } = signature;

  const trust = keyring[keyId];
  if (!trust) {
    return { ok: false, reason: `signature keyId is not in the keyring: ${keyId}` };
  }
  if (trust.revoked) {
    return { ok: false, reason: `signature key is revoked: ${keyId}` };
  }
  if (algorithm !== "ed25519" && algorithm !== "secp256k1") {
    return { ok: false, reason: `unsupported signature algorithm: ${algorithm}` };
  }
  if (trust.algorithm !== algorithm) {
    return { ok: false, reason: `signature algorithm does not match the keyring entry: ${algorithm}` };
  }

  const nowMs = Date.now();
  if (trust.validFrom && Date.parse(trust.validFrom) > nowMs) {
    return { ok: false, reason: `signature key is not yet valid: ${keyId}` };
  }
  if (trust.validTo && Date.parse(trust.validTo) < nowMs) {
    return { ok: false, reason: `signature key has expired: ${keyId}` };
  }

  const payload = canonicalGovernancePayload(action);
  const signatureBytes = Buffer.from(value, "base64");

  let key: KeyObject;
  try {
    key = toSpkiKey(trust.publicKey);
  } catch {
    return { ok: false, reason: `keyring public key is malformed: ${keyId}` };
  }

  try {
    const valid =
      algorithm === "ed25519"
        ? cryptoVerify(null, payload, key, signatureBytes)
        : cryptoVerify("sha256", payload, { key, dsaEncoding: "ieee-p1363" }, signatureBytes);
    if (!valid) {
      return { ok: false, reason: "signature does not verify against the action payload" };
    }
  } catch {
    return { ok: false, reason: `signature verification failed for ${algorithm}` };
  }

  return { ok: true };
}

/**
 * Order is deliberate: structural preconditions first, then time, then replay, then signature.
 * A caller therefore never sees "signature invalid" for an action that was never well formed.
 */
export function evaluateGovernanceAction(input: EvaluateInput): GovernanceActionOutcome {
  const { action, seenNonces, now = new Date(), keyring } = input;

  if (action.binding && !action.anchor) {
    return { state: "rejected", reason: "a binding action requires an anchor" };
  }
  if (action.anchor && !ANCHOR_FAMILIES.includes(action.anchor.family as AnchorFamily)) {
    return { state: "rejected", reason: `anchor family ${action.anchor.family} is not recognized` };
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

  if (action.binding) {
    if (!keyring) {
      return { state: "rejected", reason: "a binding action requires a keyring to verify its signature" };
    }
    const verification = verifyGovernanceSignature(action, keyring);
    if (!verification.ok) {
      return { state: "rejected", reason: `signature invalid: ${verification.reason}` };
    }
  }

  return {
    state: "accepted",
    actionId: action.actionId,
    binding: action.binding,
    anchoredAt: action.anchor ?? null
  };
}

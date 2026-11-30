import { renderFarcasterFrameHtml } from "@/lib/sidl/frameHtml";
import { observeSidlException, observeSidlResponse, startSidlTimer } from "@/lib/sidl/observability";
import type { FarcasterFrameActionPayload, VoteChoice } from "@/lib/sidl/types";
import { getVoteTally, recordVote } from "@/lib/sidl/voteStore";

export const runtime = "nodejs";

const ENDPOINT = "/frames/vote";

type GovernanceBinding =
  | { state: "configured"; provider: string; proposalId: string }
  | { state: "unavailable"; reason: string };

/**
 * The platform relays governance actions and never chooses a proposal for a client.
 * Without a provider binding there is nothing this surface may present.
 */
function governanceBinding(): GovernanceBinding {
  const provider = process.env.CONXIAN_GOVERNANCE_PROVIDER?.trim();
  const proposalId = process.env.CONXIAN_GOVERNANCE_PROPOSAL_ID?.trim();

  if (!provider) {
    return {
      state: "unavailable",
      reason:
        "No governance provider is configured. The platform routes governance actions; it does not author or host proposals.",
    };
  }
  if (!proposalId) {
    return {
      state: "unavailable",
      reason:
        "A governance provider is configured but no proposal is bound. The platform does not select a proposal on the client's behalf.",
    };
  }
  return { state: "configured", provider, proposalId };
}

function originFromRequest(req: Request): string {
  return new URL(req.url).origin;
}

function imageUrl(
  origin: string,
  params: { yes: number; no: number; last?: VoteChoice; unavailable?: boolean; t?: number }
): string {
  const t = params.t ?? Date.now();
  const last = params.last ? `&last=${encodeURIComponent(params.last)}` : "";
  if (params.unavailable) return `${origin}/frames/vote/image?state=unavailable&t=${t}`;
  return `${origin}/frames/vote/image?yes=${params.yes}&no=${params.no}${last}&t=${t}`;
}

function respond(html: string): Response {
  return new Response(html, {
    status: 200,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
  });
}

function renderUnavailable(origin: string): Response {
  return respond(
    renderFarcasterFrameHtml({
      title: "Conxian governance unavailable",
      imageUrl: imageUrl(origin, { yes: 0, no: 0, unavailable: true }),
      postUrl: `${origin}${ENDPOINT}`,
      buttons: [{ label: "Capability status", action: "link", target: `${origin}/capabilities` }],
      state: JSON.stringify({ governance: "unavailable" }),
    })
  );
}

function renderTally(
  origin: string,
  binding: Extract<GovernanceBinding, { state: "configured" }>,
  tally: { yes: number; no: number },
  last?: VoteChoice
): Response {
  return respond(
    renderFarcasterFrameHtml({
      title: "Conxian governance signal",
      imageUrl: imageUrl(origin, { yes: tally.yes, no: tally.no, last }),
      postUrl: `${origin}${ENDPOINT}`,
      buttons: [
        { label: "Signal YES", action: "post" },
        { label: "Signal NO", action: "post" },
        { label: "Tally", action: "link", target: `${origin}/api/governance/votes/${binding.proposalId}` },
      ],
      state: JSON.stringify({
        provider: binding.provider,
        proposalId: binding.proposalId,
        binding: false,
        tally,
      }),
    })
  );
}

export async function GET(req: Request): Promise<Response> {
  const startedAt = startSidlTimer();

  try {
    const origin = originFromRequest(req);
    const binding = governanceBinding();
    const response =
      binding.state === "configured"
        ? (() => {
            const tally = getVoteTally(binding.proposalId);
            return renderTally(origin, binding, { yes: tally.yes, no: tally.no });
          })()
        : renderUnavailable(origin);
    observeSidlResponse({ endpoint: ENDPOINT, method: "GET", startedAt, status: response.status });
    return response;
  } catch (error) {
    observeSidlException({ endpoint: ENDPOINT, method: "GET", startedAt, error });
    throw error;
  }
}

export async function POST(req: Request): Promise<Response> {
  const startedAt = startSidlTimer();

  try {
    const origin = originFromRequest(req);
    const binding = governanceBinding();
    if (binding.state === "unavailable") {
      const response = renderUnavailable(origin);
      observeSidlResponse({ endpoint: ENDPOINT, method: "POST", startedAt, status: response.status });
      return response;
    }

    const payload = (await req.json().catch(() => null)) as FarcasterFrameActionPayload | null;
    const buttonIndex = payload?.untrustedData?.buttonIndex;
    const fid = payload?.untrustedData?.fid;

    const choice: VoteChoice | null = buttonIndex === 1 ? "yes" : buttonIndex === 2 ? "no" : null;

    if (choice && typeof fid === "number") {
      recordVote({ proposalId: binding.proposalId, fid, choice });
    }

    const tally = getVoteTally(binding.proposalId);
    const response = renderTally(origin, binding, { yes: tally.yes, no: tally.no }, choice ?? undefined);
    observeSidlResponse({ endpoint: ENDPOINT, method: "POST", startedAt, status: response.status });
    return response;
  } catch (error) {
    observeSidlException({ endpoint: ENDPOINT, method: "POST", startedAt, error });
    throw error;
  }
}

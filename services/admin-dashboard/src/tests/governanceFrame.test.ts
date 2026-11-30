import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

describe("governance vote frame", () => {
  let tmpDir: string;
  let statePath: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "conxian-gov-frame-"));
    statePath = path.join(tmpDir, "state.json");
    process.env.SIDL_STATE_FILE = statePath;
    delete process.env.CONXIAN_GOVERNANCE_PROVIDER;
    delete process.env.CONXIAN_GOVERNANCE_PROPOSAL_ID;
    vi.resetModules();
  });

  afterEach(() => {
    delete process.env.SIDL_STATE_FILE;
    delete process.env.CONXIAN_GOVERNANCE_PROVIDER;
    delete process.env.CONXIAN_GOVERNANCE_PROPOSAL_ID;
    vi.resetModules();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it("renders unavailable and offers no vote button when no provider is configured", async () => {
    const { GET } = await import("@/app/frames/vote/route");
    const response = await GET(new Request("https://example.test/frames/vote"));
    const html = await response.text();

    expect(response.status).toBe(200);
    expect(html).toContain("Conxian governance unavailable");
    expect(html).toContain("state=unavailable");
    expect(html).not.toContain("Signal YES");
    expect(html).toContain("/capabilities");
  });

  it("records no vote when no provider is configured", async () => {
    const { POST } = await import("@/app/frames/vote/route");
    const response = await POST(
      new Request("https://example.test/frames/vote", {
        method: "POST",
        body: JSON.stringify({ untrustedData: { buttonIndex: 1, fid: 4242 } }),
      })
    );

    expect(response.status).toBe(200);
    expect(await response.text()).toContain("Conxian governance unavailable");

    if (fs.existsSync(statePath) && fs.readFileSync(statePath, "utf8").trim()) {
      const persisted = JSON.parse(fs.readFileSync(statePath, "utf8")) as { voteEvents?: unknown[] };
      expect(persisted.voteEvents ?? []).toHaveLength(0);
    }
  });

  it("binds to the configured proposal and labels the tally as a non-binding signal", async () => {
    process.env.CONXIAN_GOVERNANCE_PROVIDER = "clarity-executor";
    process.env.CONXIAN_GOVERNANCE_PROPOSAL_ID = "proposal:community-1";

    const { POST, GET } = await import("@/app/frames/vote/route");

    const posted = await POST(
      new Request("https://example.test/frames/vote", {
        method: "POST",
        body: JSON.stringify({ untrustedData: { buttonIndex: 1, fid: 4242 } }),
      })
    );
    const postedHtml = await posted.text();
    expect(postedHtml).toContain("Signal YES");
    expect(postedHtml).toContain("proposal:community-1");

    const rendered = await GET(new Request("https://example.test/frames/vote"));
    const renderedHtml = await rendered.text();
    expect(renderedHtml).toContain("yes=1");
    expect(renderedHtml).toContain("&quot;binding&quot;:false");
  });
});

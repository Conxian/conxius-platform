import { ImageResponse } from "next/og";

export const runtime = "nodejs";

function clampCount(value: string | null): number {
  const n = value ? Number(value) : NaN;
  if (!Number.isFinite(n) || n < 0) return 0;
  return Math.floor(n);
}

export async function GET(req: Request): Promise<ImageResponse> {
  const { searchParams } = new URL(req.url);
  const yes = clampCount(searchParams.get("yes"));
  const no = clampCount(searchParams.get("no"));
  const last = searchParams.get("last");
  const unavailable = searchParams.get("state") === "unavailable";

  const lastText = last === "yes" ? "Last signal: YES" : last === "no" ? "Last signal: NO" : "";

  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: 64,
          backgroundColor: "#FDFBF7",
          color: "#121212",
        }}
      >
        <div style={{ fontSize: 44, fontWeight: 700, color: "#2E403B" }}>Conxian</div>
        <div style={{ fontSize: 38, marginTop: 12 }}>
          {unavailable ? "Governance unavailable" : "Governance signal (SIDL)"}
        </div>

        {unavailable ? (
          <div style={{ display: "flex", flexDirection: "column", marginTop: 32 }}>
            <div style={{ fontSize: 28, color: "#8A1F1F" }}>No governance provider is configured.</div>
            <div style={{ fontSize: 24, marginTop: 12, color: "#555555" }}>
              The platform routes governance actions. It does not host proposals or count binding votes.
            </div>
          </div>
        ) : (
          <div style={{ display: "flex", gap: 48, marginTop: 32 }}>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <div style={{ fontSize: 24, color: "#555555" }}>YES</div>
              <div style={{ fontSize: 92, fontWeight: 800, color: "#2E403B" }}>{yes}</div>
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <div style={{ fontSize: 24, color: "#555555" }}>NO</div>
              <div style={{ fontSize: 92, fontWeight: 800, color: "#8A1F1F" }}>{no}</div>
            </div>
          </div>
        )}

        {lastText && !unavailable ? (
          <div style={{ fontSize: 26, marginTop: 12, color: "#C25E00" }}>{lastText}</div>
        ) : null}

        <div style={{ fontSize: 22, marginTop: 24, color: "#555555" }}>
          Non-binding signal. Binding governance is provider-owned.
        </div>
      </div>
    ),
    {
      width: 1200,
      height: 630,
    }
  );
}

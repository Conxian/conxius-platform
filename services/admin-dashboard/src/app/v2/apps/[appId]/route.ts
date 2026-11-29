import { NextResponse } from "next/server";

import { getFdc3Application } from "@/lib/fdc3/appd";

export const runtime = "nodejs";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ appId: string }> },
): Promise<NextResponse> {
  const { appId } = await params;
  const application = getFdc3Application(decodeURIComponent(appId));
  if (!application) {
    return NextResponse.json(
      { message: `FDC3 application not found: ${appId}` },
      { status: 404 },
    );
  }
  return NextResponse.json(application, {
    headers: { "Cache-Control": "public, max-age=300" },
  });
}

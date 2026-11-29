import { NextResponse } from "next/server";

import { getFdc3AppDirectory } from "@/lib/fdc3/appd";

export const runtime = "nodejs";

export async function GET(): Promise<NextResponse> {
  return NextResponse.json(getFdc3AppDirectory(), {
    headers: { "Cache-Control": "public, max-age=300" },
  });
}

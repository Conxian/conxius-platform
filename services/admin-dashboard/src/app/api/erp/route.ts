import { NextResponse } from "next/server";
import { getErpDashboardData } from "@/lib/sidl/erp";
import { ErpNextError, ErpNotConfiguredError } from "@/lib/sidl/erpnext";
import { validateAdminAuth } from "@/lib/support/auth";

export async function GET(req: Request) {
  const authError = await validateAdminAuth(req);
  if (authError) return authError;

  try {
    const data = await getErpDashboardData();
    return NextResponse.json(data);
  } catch (error) {
    if (error instanceof ErpNotConfiguredError) {
      return NextResponse.json(
        { error: "erp_backend_unavailable", detail: "ERPNext credentials are not configured." },
        { status: 503 }
      );
    }
    if (error instanceof ErpNextError) {
      console.error("[ERP] ERPNext request failed", { status: error.status, message: error.message });
      return NextResponse.json(
        { error: "erp_backend_error", detail: "ERPNext request failed." },
        { status: 502 }
      );
    }
    throw error;
  }
}

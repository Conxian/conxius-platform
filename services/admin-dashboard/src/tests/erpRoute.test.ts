import { vi, describe, test, expect, beforeEach, afterEach } from "vitest";

vi.mock("server-only", () => ({}));

import { GET } from "../app/api/erp/route";

const originalEnv = { ...process.env };

beforeEach(() => {
  process.env.ADMIN_DASHBOARD_API_KEY = "test-admin-key";
  delete process.env.ERPNEXT_URL;
  delete process.env.ERPNEXT_API_KEY;
  delete process.env.ERPNEXT_API_SECRET;
  delete process.env.ERP_SIMULATION_ENABLED;
});

afterEach(() => {
  vi.unstubAllEnvs();
  process.env = { ...originalEnv };
});

describe("GET /api/erp", () => {
  test("returns 503 when ERPNext is not configured", async () => {
    const response = await GET(
      new Request("http://localhost/api/erp", {
        headers: { "X-Admin-API-Key": "test-admin-key" }
      })
    );

    expect(response.status).toBe(503);
    await expect(response.json()).resolves.toMatchObject({ error: "erp_backend_unavailable" });
  });

  test("does not expose simulated data even if the simulation flag is set", async () => {
    process.env.ERP_SIMULATION_ENABLED = "true";
    vi.stubEnv("NODE_ENV", "production");

    const response = await GET(
      new Request("http://localhost/api/erp", {
        headers: { "X-Admin-API-Key": "test-admin-key" }
      })
    );

    expect(response.status).toBe(503);
  });
});

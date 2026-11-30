import { vi, describe, test, expect } from "vitest";

vi.mock("server-only", () => ({}));

import {
  ErpNextClient,
  ErpNextError,
  getErpNextConfig,
  getErpNextDashboardData,
  type ErpNextTransport
} from "../lib/sidl/erpnext";

const config = {
  baseUrl: "https://erp.example.test",
  apiKey: "key",
  apiSecret: "secret",
  timeoutMs: 1000
};

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

describe("ERPNext read-only bridge", () => {
  test("requires URL, API key, and API secret", () => {
    expect(getErpNextConfig({ NODE_ENV: "test" } as NodeJS.ProcessEnv)).toBeNull();
    expect(getErpNextConfig({ NODE_ENV: "test", ERPNEXT_URL: "https://erp.example.test" } as NodeJS.ProcessEnv)).toBeNull();
    expect(
      getErpNextConfig({
        NODE_ENV: "test",
        ERPNEXT_URL: "https://erp.example.test/",
        ERPNEXT_API_KEY: "key",
        ERPNEXT_API_SECRET: "secret",
        ERPNEXT_TIMEOUT_MS: "2500"
      } as NodeJS.ProcessEnv)
    ).toEqual({
      baseUrl: "https://erp.example.test",
      apiKey: "key",
      apiSecret: "secret",
      timeoutMs: 2500
    });
  });

  test("sends a token-authenticated bounded request", async () => {
    const calls: { input: string; init: RequestInit }[] = [];
    const transport: ErpNextTransport = async (input, init) => {
      calls.push({ input, init });
      return jsonResponse({ data: [{ name: "Cash - C" }] });
    };

    const rows = await new ErpNextClient(config, transport).list("Account", {
      fields: ["name"],
      filters: [["is_group", "=", 0]],
      limit: 5
    });

    expect(rows).toEqual([{ name: "Cash - C" }]);
    expect(calls).toHaveLength(1);
    expect(calls[0].input).toContain("/api/resource/Account");
    expect(calls[0].input).toContain("limit_page_length=5");
    expect(calls[0].init.headers).toMatchObject({
      Authorization: "token key:secret",
      Accept: "application/json"
    });
    expect(calls[0].init.signal).toBeInstanceOf(AbortSignal);
  });

  test("maps live ERPNext records without inventing values", async () => {
    const transport: ErpNextTransport = async (input) => {
      if (input.includes("/Account")) {
        return jsonResponse({
          data: [
            { name: "Cash - C", account_type: "Cash", account_currency: "btc", balance: 1.25 },
            { name: "Bank - C", account_type: "Bank", account_currency: "usdt", balance: "1000" },
            { name: "Debtors - C", account_type: "Receivable", account_currency: "USD", balance: 50 }
          ]
        });
      }
      if (input.includes("/Employee")) {
        return jsonResponse({
          data: [
            { name: "HR-EMP-1", employee_name: "Ada", custom_ubi_id: "ubi:btc:abc", custom_base_salary_btc: 0.5 },
            { name: "HR-EMP-2", employee_name: "Grace" }
          ]
        });
      }
      return jsonResponse({
        data: [
          {
            name: "SINV-1",
            customer: "CUST-1",
            customer_name: "Satoshi Corp",
            custom_amount_btc: "2.5",
            status: "Paid",
            posting_date: "2026-11-30"
          }
        ]
      });
    };

    const data = await getErpNextDashboardData(config, transport);

    expect(data.treasury).toEqual([
      { id: "Cash - C", ticker: "BTC", balance: "1.25" },
      { id: "Bank - C", ticker: "USDT", balance: "1000" }
    ]);
    expect(data.employees).toEqual([
      { id: "HR-EMP-1", name: "Ada", ubi_id: "ubi:btc:abc", base_salary_btc: "0.5" },
      { id: "HR-EMP-2", name: "Grace", ubi_id: "", base_salary_btc: "" }
    ]);
    expect(data.invoices).toEqual([
      {
        id: "SINV-1",
        customer_name: "Satoshi Corp",
        amount_btc: "2.5",
        status: "Paid",
        created_at: "2026-11-30"
      }
    ]);
    expect(data.computeLogs).toEqual([]);
    expect(data.simulation).toBeUndefined();
  });

  test("fails with an HTTP status instead of returning partial data", async () => {
    const transport: ErpNextTransport = async () => jsonResponse({ exc: "forbidden" }, 403);
    await expect(new ErpNextClient(config, transport).list("Account", { fields: ["name"] }))
      .rejects.toMatchObject({ name: "ErpNextError", status: 403 });
  });

  test("rejects malformed payloads", async () => {
    const transport: ErpNextTransport = async () => jsonResponse({ data: { name: "not-a-list" } });
    await expect(new ErpNextClient(config, transport).list("Account", { fields: ["name"] }))
      .rejects.toBeInstanceOf(ErpNextError);
  });
});

import "server-only";
import type { ErpAiComputeLog, ErpDashboardData, ErpEmployee, ErpInvoice, ErpTreasuryAsset } from "./types";

const DEFAULT_TIMEOUT_MS = 5_000;
const DEFAULT_LIMIT = 200;

export type ErpNextConfig = {
  baseUrl: string;
  apiKey: string;
  apiSecret: string;
  timeoutMs: number;
};

export type ErpNextTransport = (input: string, init: RequestInit) => Promise<Response>;

export class ErpNotConfiguredError extends Error {
  constructor(message = "ERPNext is not configured") {
    super(message);
    this.name = "ErpNotConfiguredError";
  }
}

export class ErpNextError extends Error {
  constructor(
    message: string,
    readonly status?: number
  ) {
    super(message);
    this.name = "ErpNextError";
  }
}

type ErpNextAccount = {
  name: string;
  account_name?: string;
  account_currency?: string;
  balance?: number | string;
  account_type?: string;
};

type ErpNextEmployee = {
  name: string;
  employee_name?: string;
  custom_ubi_id?: string;
  custom_base_salary_btc?: number | string;
};

type ErpNextSalesInvoice = {
  name: string;
  customer?: string;
  customer_name?: string;
  custom_amount_btc?: number | string;
  status?: string;
  posting_date?: string;
};

function parseTimeout(value: string | undefined): number {
  const parsed = Number.parseInt(value ?? "", 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : DEFAULT_TIMEOUT_MS;
}

export function getErpNextConfig(env: NodeJS.ProcessEnv = process.env): ErpNextConfig | null {
  const baseUrl = env.ERPNEXT_URL?.trim();
  const apiKey = env.ERPNEXT_API_KEY?.trim();
  const apiSecret = env.ERPNEXT_API_SECRET?.trim();
  if (!baseUrl || !apiKey || !apiSecret) return null;

  return {
    baseUrl: baseUrl.replace(/\/+$/, ""),
    apiKey,
    apiSecret,
    timeoutMs: parseTimeout(env.ERPNEXT_TIMEOUT_MS),
  };
}

function formatAmount(value: number | string | undefined): string {
  if (value === undefined || value === null || value === "") return "";
  return String(value);
}

export class ErpNextClient {
  constructor(
    private readonly config: ErpNextConfig,
    private readonly transport: ErpNextTransport = fetch
  ) {}

  async list<T>(
    doctype: string,
    options: { fields: string[]; filters?: unknown[][]; limit?: number } = { fields: ["name"] }
  ): Promise<T[]> {
    const url = new URL(`/api/resource/${encodeURIComponent(doctype)}`, this.config.baseUrl);
    url.searchParams.set("fields", JSON.stringify(options.fields));
    url.searchParams.set("limit_page_length", String(options.limit ?? DEFAULT_LIMIT));
    if (options.filters?.length) {
      url.searchParams.set("filters", JSON.stringify(options.filters));
    }

    let response: Response;
    try {
      response = await this.transport(url.toString(), {
        method: "GET",
        headers: {
          Accept: "application/json",
          Authorization: `token ${this.config.apiKey}:${this.config.apiSecret}`,
        },
        signal: AbortSignal.timeout(this.config.timeoutMs),
      });
    } catch (error) {
      throw new ErpNextError(`ERPNext request failed for ${doctype}: ${(error as Error).message}`);
    }

    if (!response.ok) {
      throw new ErpNextError(`ERPNext returned ${response.status} for ${doctype}`, response.status);
    }

    const payload = (await response.json()) as { data?: T[] };
    if (!Array.isArray(payload.data)) {
      throw new ErpNextError(`ERPNext returned an invalid payload for ${doctype}`);
    }
    return payload.data;
  }
}

export async function getErpNextDashboardData(
  config: ErpNextConfig,
  transport: ErpNextTransport = fetch
): Promise<ErpDashboardData> {
  const client = new ErpNextClient(config, transport);
  const [accounts, employees, invoices] = await Promise.all([
    client.list<ErpNextAccount>("Account", {
      fields: ["name", "account_name", "account_currency", "balance", "account_type"],
      filters: [["is_group", "=", 0]],
    }),
    client.list<ErpNextEmployee>("Employee", {
      fields: ["name", "employee_name", "custom_ubi_id", "custom_base_salary_btc"],
      filters: [["status", "=", "Active"]],
    }),
    client.list<ErpNextSalesInvoice>("Sales Invoice", {
      fields: ["name", "customer", "customer_name", "custom_amount_btc", "status", "posting_date"],
      filters: [["docstatus", "=", 1]],
    }),
  ]);

  const treasury: ErpTreasuryAsset[] = accounts
    .filter((account) => account.account_type === "Bank" || account.account_type === "Cash")
    .map((account) => ({
      id: account.name,
      ticker: (account.account_currency || "USD").toUpperCase(),
      balance: formatAmount(account.balance),
    }));

  const mappedEmployees: ErpEmployee[] = employees.map((employee) => ({
    id: employee.name,
    name: employee.employee_name || employee.name,
    ubi_id: employee.custom_ubi_id ?? "",
    base_salary_btc: formatAmount(employee.custom_base_salary_btc),
  }));

  const mappedInvoices: ErpInvoice[] = invoices.map((invoice) => ({
    id: invoice.name,
    customer_name: invoice.customer_name || invoice.customer || "",
    amount_btc: formatAmount(invoice.custom_amount_btc),
    status: invoice.status ?? "",
    created_at: invoice.posting_date ?? "",
  }));

  // No live compute-log DocType exists yet; an empty list is the honest result.
  const computeLogs: ErpAiComputeLog[] = [];

  return {
    treasury,
    employees: mappedEmployees,
    invoices: mappedInvoices,
    computeLogs,
  };
}

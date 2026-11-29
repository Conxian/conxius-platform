/**
 * FDC3 3.0 mapping bridge between Conxian CJCS job cards and the standard
 * desktop interoperability contexts/intents.
 *
 * This module is deliberately transport-agnostic. A Desktop Agent, a web
 * Connector, or a test harness can call it without pretending that Android
 * intent actions are FDC3.
 */

export type Fdc3ContextType =
  | "fdc3.instrument"
  | "fdc3.instrumentList"
  | "fdc3.payment"
  | "fdc3.contact"
  | "conxian.context";

export interface Fdc3InstrumentContext {
  type: "fdc3.instrument";
  name?: string;
  id: Record<string, string>;
}

export interface Fdc3InstrumentListContext {
  type: "fdc3.instrumentList";
  name?: string;
  instruments: Fdc3InstrumentContext[];
}

export interface Fdc3Party {
  name?: string;
  account: string;
  agent?: string;
}

export interface Fdc3PaymentContext {
  type: "fdc3.payment";
  id: Record<string, string>;
  name?: string;
  amount: number;
  currency: string;
  debtor: Fdc3Party;
  creditor: Fdc3Party;
  networkRouting?: Record<string, string>;
}

export interface Fdc3ContactContext {
  type: "fdc3.contact";
  name?: string;
  id: Record<string, string>;
}

export interface ConxianContext {
  type: "conxian.context";
  name?: string;
  id: Record<string, string>;
}

export type Fdc3Context =
  | Fdc3InstrumentContext
  | Fdc3InstrumentListContext
  | Fdc3PaymentContext
  | Fdc3ContactContext
  | ConxianContext;

export interface CJCSJob {
  id: string;
  type: string;
  instrument?: string;
  counterparty?: string;
  amount?: number;
  currency?: string;
  debtor?: Fdc3Party;
  creditor?: Fdc3Party;
  uetr?: string;
}

export class FDC3MappingError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "FDC3MappingError";
  }
}

export const STANDARD_FDC3_INTENTS = [
  "CreateInteraction",
  "CreateOrUpdateProfile",
  "GetUser",
  "SendChatMessage",
  "StartCall",
  "StartChat",
  "StartEmail",
  "StartPayment",
  "ViewAnalysis",
  "ViewChart",
  "ViewChat",
  "ViewContact",
  "ViewHoldings",
  "ViewInstrument",
  "ViewInteractions",
  "ViewMessages",
  "ViewNews",
  "ViewOrders",
  "ViewProfile",
  "ViewQuote",
  "ViewResearch",
] as const;

export type StandardFdc3Intent = (typeof STANDARD_FDC3_INTENTS)[number];

export function isStandardFdc3Intent(intent: string): intent is StandardFdc3Intent {
  return (STANDARD_FDC3_INTENTS as readonly string[]).includes(intent);
}

function assertPayment(context: Fdc3PaymentContext): void {
  if (!Number.isFinite(context.amount) || context.amount <= 0) {
    throw new FDC3MappingError("fdc3.payment amount must be a finite positive number");
  }
  if (!/^[A-Z]{3}$/.test(context.currency)) {
    throw new FDC3MappingError("fdc3.payment currency must be a three-letter uppercase ISO 4217 code");
  }
  if (Object.values(context.id).every((value) => value.trim().length === 0)) {
    throw new FDC3MappingError("fdc3.payment requires at least one identifier (for example UETR)");
  }
  if (!context.debtor.account.trim() || !context.creditor.account.trim()) {
    throw new FDC3MappingError("fdc3.payment requires debtor.account and creditor.account");
  }
}

export class FDC3Resolver {
  /**
   * Map a Conxian Job Card to a standard FDC3 context.
   *
   * Settlement is a payment instruction, not a contact. It therefore maps to
   * `fdc3.payment` and fails closed when the ISO 20022 payment fields are
   * missing instead of silently emitting a semantically wrong context.
   */
  public static mapCJCSToFDC3(job: CJCSJob): Fdc3Context {
    switch (job.type) {
      case "DEX_SWAP":
      case "SBTC_WRAP": {
        const pair = job.instrument?.trim();
        if (!pair) {
          throw new FDC3MappingError(`${job.type} requires an instrument pair`);
        }
        const [base, quote] = pair.split("/").map((part) => part.trim());
        if (quote) {
          return {
            type: "fdc3.instrumentList",
            name: pair,
            instruments: [
              { type: "fdc3.instrument", id: { ticker: base } },
              { type: "fdc3.instrument", id: { ticker: quote } },
            ],
          };
        }
        return {
          type: "fdc3.instrument",
          name: pair,
          id: { ticker: pair },
        };
      }
      case "SETTLEMENT": {
        if (!job.amount || !job.currency || !job.debtor || !job.creditor) {
          throw new FDC3MappingError(
            "SETTLEMENT requires amount, currency, debtor.account, and creditor.account",
          );
        }
        const payment: Fdc3PaymentContext = {
          type: "fdc3.payment",
          id: { UETR: job.uetr ?? job.id },
          name: "ISO 20022 pacs.008 Settlement",
          amount: job.amount,
          currency: job.currency.toUpperCase(),
          debtor: job.debtor,
          creditor: job.creditor,
          networkRouting: {
            rail: "ISO20022",
            messageType: "pacs.008",
          },
        };
        assertPayment(payment);
        return payment;
      }
      case "CONTACT":
      case "COUNTERPARTY":
        if (!job.counterparty) {
          throw new FDC3MappingError(`${job.type} requires a counterparty identifier`);
        }
        return {
          type: "fdc3.contact",
          name: job.counterparty,
          id: { ubi: job.counterparty },
        };
      default:
        return {
          type: "conxian.context",
          name: `Conxian ${job.type} job`,
          id: { jobId: job.id, jobType: job.type },
        };
    }
  }

  /**
   * Resolve a standard FDC3 intent to the Conxian USI action it should trigger.
   * Unknown or mismatched combinations fail closed to `usi:unknown_action`.
   */
  public static resolveIntentToUSI(intent: string, context: Fdc3Context): string {
    if (!isStandardFdc3Intent(intent)) {
      return "usi:unknown_action";
    }

    switch (intent) {
      case "ViewInstrument":
        return context.type === "fdc3.instrument" || context.type === "fdc3.instrumentList"
          ? "usi:monitor_liquidity"
          : "usi:unknown_action";
      case "ViewQuote":
        return context.type === "fdc3.instrument" ? "usi:quote" : "usi:unknown_action";
      case "ViewChart":
        return context.type === "fdc3.instrument" || context.type === "fdc3.instrumentList"
          ? "usi:view_chart"
          : "usi:unknown_action";
      case "ViewOrders":
        return context.type === "fdc3.instrument" || context.type === "fdc3.contact"
          ? "usi:view_orders"
          : "usi:unknown_action";
      case "ViewHoldings":
        return context.type === "fdc3.instrument" || context.type === "fdc3.instrumentList"
          ? "usi:view_holdings"
          : "usi:unknown_action";
      case "ViewAnalysis":
        return context.type === "fdc3.instrument" || context.type === "fdc3.instrumentList"
          ? "usi:view_analysis"
          : "usi:unknown_action";
      case "StartPayment":
        return context.type === "fdc3.payment" ? "usi:initiate_settlement" : "usi:unknown_action";
      case "ViewContact":
      case "ViewProfile":
        return context.type === "fdc3.contact" ? "usi:view_counterparty" : "usi:unknown_action";
      case "GetUser":
        return "usi:identify_user";
      default:
        return "usi:unknown_action";
    }
  }
}

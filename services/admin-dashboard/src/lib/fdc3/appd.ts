/**
 * Minimal, standards-shaped FDC3 3.0 App Directory records for Conxian.
 *
 * The records intentionally use only standard intents and contexts. Conxian
 * specific payloads use a namespaced `conxian.*` type instead of pretending to
 * be a standard FDC3 type.
 */

export type Fdc3AppType = "web" | "native" | "citrix" | "onlineNative" | "other";

export interface Fdc3IntentDefinition {
  contexts: string[];
  resultType?: string;
}

export interface Fdc3ApplicationInterop {
  intents: {
    listensFor: Record<string, Fdc3IntentDefinition>;
    raises?: Record<string, string[]>;
  };
  userChannels?: {
    broadcasts?: string[];
    listensFor?: string[];
  };
  appChannels?: Array<{
    id: string;
    description?: string;
    broadcasts?: string[];
    listensFor?: string[];
  }>;
}

export interface Fdc3ApplicationRecord {
  appId: string;
  title: string;
  type: Fdc3AppType;
  details: { url: string };
  version: string;
  fdc3Version: string;
  tooltip?: string;
  description: string;
  categories: string[];
  interop: Fdc3ApplicationInterop;
}

export const CONXIAN_FDC3_APPS: Fdc3ApplicationRecord[] = [
  {
    appId: "conxian.connector",
    title: "Conxian Connector",
    type: "web",
    details: { url: "https://app.conxian-labs.com/fdc3" },
    version: "0.1.0",
    fdc3Version: ">=2.2 <4.0",
    tooltip: "Conxian treasury, signing, and settlement workflows",
    description:
      "Conxian desktop interoperability surface for instrument context, payment initiation, treasury views, and hardware-backed signing. Payment execution requires a configured Conxian Gateway endpoint.",
    categories: ["trading system", "order management", "market data", "security"],
    interop: {
      intents: {
        listensFor: {
          StartPayment: {
            contexts: ["fdc3.payment"],
            resultType: "fdc3.transactionResult",
          },
          ViewInstrument: { contexts: ["fdc3.instrument"] },
          ViewQuote: { contexts: ["fdc3.instrument"] },
          ViewOrders: {
            contexts: ["fdc3.order", "fdc3.instrument", "fdc3.contact"],
          },
          ViewHoldings: {
            contexts: ["fdc3.instrument", "fdc3.instrumentList", "fdc3.organization"],
          },
          ViewAnalysis: {
            contexts: ["fdc3.instrument", "fdc3.organization", "fdc3.portfolio"],
          },
          ViewChart: {
            contexts: [
              "fdc3.chart",
              "fdc3.instrument",
              "fdc3.instrumentList",
              "fdc3.portfolio",
              "fdc3.position",
            ],
          },
          ViewNews: {
            contexts: [
              "fdc3.country",
              "fdc3.instrument",
              "fdc3.instrumentList",
              "fdc3.organization",
              "fdc3.portfolio",
            ],
          },
          ViewResearch: {
            contexts: ["fdc3.contact", "fdc3.instrument", "fdc3.organization"],
          },
          ViewContact: { contexts: ["fdc3.contact"] },
          ViewProfile: { contexts: ["fdc3.contact", "fdc3.organization"] },
        },
      },
      userChannels: {
        listensFor: ["fdc3.instrument"],
      },
      appChannels: [
        {
          id: "conxian.quotes",
          description: "Conxian quote and liquidity context stream",
          listensFor: ["fdc3.instrument"],
        },
      ],
    },
  },
];

const FDC3_VERSION_RANGE = /^(?:(?:<=|>=|<|>|=|~|\^)\s?)?\d+\.\d+(?:\s(?:(?:<=|>=|<|>|=|~|\^)\s?)?\d+\.\d+)*$/;

function assertContextType(contextType: string, label: string): void {
  if (!contextType.includes(".")) {
    throw new Error(`${label} must be a namespaced FDC3 context type (received "${contextType}")`);
  }
}

export function assertFdc3AppDirectory(records: Fdc3ApplicationRecord[] = CONXIAN_FDC3_APPS): void {
  if (records.length === 0) {
    throw new Error("FDC3 App Directory must contain at least one application");
  }
  const appIds = new Set<string>();
  for (const record of records) {
    if (!record.appId.trim()) throw new Error("FDC3 appId is required");
    if (appIds.has(record.appId)) throw new Error(`duplicate FDC3 appId: ${record.appId}`);
    appIds.add(record.appId);

    if (!record.title.trim()) throw new Error(`${record.appId}: title is required`);
    if (!record.version.trim()) throw new Error(`${record.appId}: version is required`);
    if (!FDC3_VERSION_RANGE.test(record.fdc3Version)) {
      throw new Error(`${record.appId}: invalid fdc3Version range "${record.fdc3Version}"`);
    }
    if (record.type === "web" && !/^https:\/\//.test(record.details.url)) {
      throw new Error(`${record.appId}: web app details.url must be HTTPS`);
    }
    if (record.categories.length === 0) {
      throw new Error(`${record.appId}: at least one category is required`);
    }

    const listensFor = Object.entries(record.interop.intents.listensFor);
    if (listensFor.length === 0) {
      throw new Error(`${record.appId}: at least one listened-for intent is required`);
    }
    for (const [intent, definition] of listensFor) {
      if (!intent.trim()) throw new Error(`${record.appId}: empty intent name`);
      if (definition.contexts.length === 0) {
        throw new Error(`${record.appId}: ${intent} must declare at least one context`);
      }
      for (const contextType of definition.contexts) {
        assertContextType(contextType, `${record.appId}: ${intent}`);
      }
      if (definition.resultType) {
        assertContextType(definition.resultType, `${record.appId}: ${intent}.resultType`);
      }
    }
    for (const [intent, contexts] of Object.entries(record.interop.intents.raises ?? {})) {
      if (contexts.length === 0) {
        throw new Error(`${record.appId}: raised intent ${intent} must declare at least one context`);
      }
      for (const contextType of contexts) {
        assertContextType(contextType, `${record.appId}: raises.${intent}`);
      }
    }
  }
}

export function getFdc3AppDirectory(): { applications: Fdc3ApplicationRecord[]; message: string } {
  assertFdc3AppDirectory();
  return {
    applications: CONXIAN_FDC3_APPS,
    message: "Conxian FDC3 App Directory",
  };
}

export function getFdc3Application(appId: string): Fdc3ApplicationRecord | undefined {
  assertFdc3AppDirectory();
  return CONXIAN_FDC3_APPS.find((record) => record.appId === appId);
}

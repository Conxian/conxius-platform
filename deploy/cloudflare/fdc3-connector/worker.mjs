const APP_ID = "conxian.connector";
const APP_VERSION = "0.1.0";
const APP_URL = "https://app.conxian-labs.com/fdc3";

const APPD = Object.freeze({
  appId: APP_ID,
  title: "Conxian Connector",
  type: "web",
  details: { url: APP_URL },
  version: APP_VERSION,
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
});

const HTML = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Conxian Connector</title>
  <style>
    :root { color-scheme: dark; font-family: Inter, ui-sans-serif, system-ui, sans-serif; }
    body { margin: 0; background: #0b0d12; color: #e8ecf5; }
    main { max-width: 820px; margin: 0 auto; padding: 48px 24px; }
    h1 { font-size: 28px; letter-spacing: -0.02em; margin: 0 0 8px; }
    p { color: #aab3c5; line-height: 1.6; }
    code { color: #c8d5ff; }
    .badge { display: inline-block; border: 1px solid #2a3245; border-radius: 999px; padding: 4px 10px; font-size: 12px; color: #aab3c5; }
    .status { margin: 24px 0; border: 1px solid #2a3245; border-radius: 12px; padding: 18px; background: #10141c; }
    .status.ok { border-color: #2f6f4e; }
    .status.warn { border-color: #6f5a2f; }
    .status strong { display: block; margin-bottom: 6px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #0b0f17; border: 1px solid #222a3a; border-radius: 8px; padding: 14px; color: #c8d5ff; }
    #log { max-height: 240px; overflow: auto; }
    .muted { color: #778198; font-size: 13px; }
  </style>
</head>
<body>
<main>
  <span class="badge">FDC3 3.0 web app</span>
  <h1>Conxian Connector</h1>
  <p>Instrument, treasury, and payment context surface for Conxian. Open this URL from an FDC3 Desktop Agent. The agent injects <code>window.fdc3</code> and fires <code>fdc3Ready</code>; this page does not ship its own Desktop Agent.</p>

  <section id="status" class="status warn">
    <strong id="status-title">Waiting for an FDC3 Desktop Agent</strong>
    <span id="status-detail">If this message persists, the page was opened in a plain browser rather than an FDC3 host.</span>
  </section>

  <p class="muted">App ID: <code>${APP_ID}</code> · Version: <code>${APP_VERSION}</code></p>
  <p class="muted">App Directory: <a href="/fdc3/appd.json" style="color:#9db4ff">/fdc3/appd.json</a></p>

  <h2 style="font-size:16px;margin-top:32px">Context log</h2>
  <pre id="log">No intent received yet.</pre>
</main>
<script>
  const statusEl = document.getElementById("status");
  const titleEl = document.getElementById("status-title");
  const detailEl = document.getElementById("status-detail");
  const logEl = document.getElementById("log");
  let connected = false;

  function setStatus(title, detail, tone) {
    titleEl.textContent = title;
    detailEl.textContent = detail;
    statusEl.className = "status " + (tone || "warn");
  }

  function log(message, value) {
    const line = new Date().toISOString() + "  " + message +
      (value === undefined ? "" : "\\n" + JSON.stringify(value, null, 2));
    logEl.textContent = line + "\\n\\n" + logEl.textContent;
  }

  function isPayment(context) {
    return Boolean(
      context &&
      context.type === "fdc3.payment" &&
      context.amount > 0 &&
      /^[A-Z]{3}$/.test(context.currency || "") &&
      context.debtor && context.debtor.account &&
      context.creditor && context.creditor.account
    );
  }

  async function submitPayment(context) {
    const response = await fetch("/fdc3/payments", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(context),
    });
    const result = await response.json().catch(() => null);
    if (!result) {
      return {
        type: "fdc3.transactionResult",
        status: "Failed",
        context,
        message: "The Conxian Gateway payment endpoint is not configured for this connector deployment.",
      };
    }
    return result;
  }

  async function handlePayment(context) {
    log("StartPayment", context);
    if (!isPayment(context)) {
      return {
        type: "fdc3.transactionResult",
        status: "Failed",
        context,
        message: "Invalid fdc3.payment context: amount, ISO 4217 currency, debtor.account, and creditor.account are required.",
      };
    }
    return submitPayment(context);
  }

  async function connect(agent) {
    if (connected || !agent) return;
    connected = true;
    setStatus("Connected to the Desktop Agent", "Intent listeners are registered. Raise an intent from the host to test this connector.", "ok");
    log("Desktop Agent connected");

    const listeners = [
      ["ViewInstrument", (context) => log("ViewInstrument", context)],
      ["ViewQuote", (context) => log("ViewQuote", context)],
      ["ViewOrders", (context) => log("ViewOrders", context)],
      ["ViewHoldings", (context) => log("ViewHoldings", context)],
      ["ViewAnalysis", (context) => log("ViewAnalysis", context)],
      ["ViewChart", (context) => log("ViewChart", context)],
      ["ViewNews", (context) => log("ViewNews", context)],
      ["ViewResearch", (context) => log("ViewResearch", context)],
      ["ViewContact", (context) => log("ViewContact", context)],
      ["ViewProfile", (context) => log("ViewProfile", context)],
      ["StartPayment", handlePayment],
    ];

    for (const [intent, listener] of listeners) {
      await agent.addIntentListener(intent, listener);
      log("Listening for " + intent);
    }

    try {
      const channels = await agent.getUserChannels();
      log("User channels", channels.map((channel) => channel.id));

      const current = await agent.getCurrentChannel();
      if (current) {
        await current.addContextListener("fdc3.instrument", (context) =>
          log("User channel fdc3.instrument", context)
        );
        log("Listening on user channel", current.id);
      }

      const quotes = await agent.getOrCreateChannel("conxian.quotes");
      await quotes.addContextListener("fdc3.instrument", (context) =>
        log("conxian.quotes fdc3.instrument", context)
      );
      log("Joined app channel", quotes.id);
    } catch (error) {
      log("Channel setup failed", String(error));
    }
  }

  if (window.fdc3) {
    connect(window.fdc3);
  } else {
    window.addEventListener("fdc3Ready", () => connect(window.fdc3));
    setTimeout(() => {
      if (!connected) {
        setStatus(
          "No FDC3 Desktop Agent detected",
          "Open this URL from an FDC3-capable host. A plain browser cannot provide the FDC3 API.",
          "warn"
        );
      }
    }, 2500);
  }
</script>
</body>
</html>`;

function json(body, status = 200) {
  return new Response(JSON.stringify(body, null, 2), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": "*",
      "cache-control": "public, max-age=300",
    },
  });
}

function html() {
  return new Response(HTML, {
    status: 200,
    headers: {
      "content-type": "text/html; charset=utf-8",
      "content-security-policy":
        "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'",
      "referrer-policy": "no-referrer",
      "x-content-type-options": "nosniff",
      "cache-control": "no-store",
    },
  });
}

function paymentUnavailable() {
  return json(
    {
      type: "fdc3.transactionResult",
      status: "Failed",
      message:
        "This Connector deployment is reachable, but no Conxian Gateway fdc3.payment endpoint is configured. Set CONXIAN_GATEWAY_FDC3_PAYMENT_URL before enabling payment translation.",
    },
    501
  );
}

export default {
  async fetch(request, env = {}) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (path === "/") {
      return Response.redirect(APP_URL, 302);
    }
    if (path === "/fdc3" || path === "/fdc3/") {
      return html();
    }
    if (path === "/fdc3/appd.json" || path === "/v2/apps") {
      return json({ applications: [APPD], message: "Conxian FDC3 App Directory" });
    }
    if (path === "/fdc3/apps/" + APP_ID || path === "/v2/apps/" + APP_ID) {
      return json(APPD);
    }
    if (path === "/health") {
      return json({ status: "ok", appId: APP_ID, version: APP_VERSION });
    }
    if (path === "/fdc3/payments") {
      if (request.method !== "POST") {
        return json({ error: "method not allowed" }, 405);
      }
      const target = env.CONXIAN_GATEWAY_FDC3_PAYMENT_URL;
      if (!target) {
        return paymentUnavailable();
      }
      const headers = { "content-type": "application/json" };
      if (env.CONXIAN_GATEWAY_FDC3_PAYMENT_TOKEN) {
        headers.authorization = `Bearer ${env.CONXIAN_GATEWAY_FDC3_PAYMENT_TOKEN}`;
      }
      const upstream = await fetch(target, {
        method: "POST",
        headers,
        body: await request.text(),
      });
      return new Response(upstream.body, {
        status: upstream.status,
        headers: {
          "content-type":
            upstream.headers.get("content-type") || "application/json; charset=utf-8",
          "cache-control": "no-store",
        },
      });
    }

    return json({ error: "not found" }, 404);
  },
};

export { APPD, APP_ID, APP_VERSION, APP_URL };

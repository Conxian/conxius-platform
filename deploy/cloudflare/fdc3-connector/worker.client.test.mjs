import test from "node:test";
import assert from "node:assert/strict";
import vm from "node:vm";
import worker from "./worker.mjs";

const base = "https://app.conxian-labs.com";

async function loadConnector({ fetchImpl } = {}) {
  const response = await worker.fetch(new Request(`${base}/fdc3`), {});
  const html = await response.text();
  const script = html.match(/<script>([\s\S]*)<\/script>/)?.[1];
  assert.ok(script, "connector page has an inline script");

  const elements = {
    status: { className: "" },
    "status-title": { textContent: "" },
    "status-detail": { textContent: "" },
    log: { textContent: "No intent received yet." },
  };
  const listeners = {};
  let resolveReady;
  const ready = new Promise((resolve) => {
    resolveReady = resolve;
  });
  const calls = [];
  const channelListeners = [];

  function channel(id) {
    return {
      id,
      async addContextListener(type, listener) {
        channelListeners.push({ id, type, listener });
        return () => {};
      },
    };
  }

  const agent = {
    async addIntentListener(intent, listener) {
      listeners[intent] = listener;
      if (Object.keys(listeners).length === 11) resolveReady();
      return () => {};
    },
    async getUserChannels() {
      return [{ id: "fdc3.channel.1" }];
    },
    async getCurrentChannel() {
      return channel("fdc3.channel.1");
    },
    async getOrCreateChannel(id) {
      return channel(id);
    },
  };

  const context = {
    window: {
      fdc3: agent,
      addEventListener() {},
    },
    document: {
      getElementById(id) {
        return elements[id] || {};
      },
    },
    fetch: async (url, init) => {
      calls.push({ url, init });
      return (
        fetchImpl?.(url, init) ?? {
          ok: true,
          async json() {
            return {
              type: "fdc3.transactionResult",
              status: "Created",
              message: "translated",
            };
          },
        }
      );
    },
    setTimeout() {
      return 0;
    },
    Date,
    JSON,
    console,
  };

  vm.createContext(context);
  vm.runInContext(script, context);
  await ready;

  return { listeners, calls, elements, channelListeners };
}

const payment = {
  type: "fdc3.payment",
  id: { UETR: "123e4567-e89b-12d3-a456-426614174000" },
  amount: 125.55,
  currency: "ZAR",
  debtor: { account: "ZA12345678901234567890" },
  creditor: { account: "ZA09876543210987654321" },
};

test("connector page registers FDC3 intent listeners and returns a transaction result", async () => {
  const { listeners, calls, elements, channelListeners } = await loadConnector();

  assert.deepEqual(Object.keys(listeners).sort(), [
    "StartPayment",
    "ViewAnalysis",
    "ViewChart",
    "ViewContact",
    "ViewHoldings",
    "ViewInstrument",
    "ViewNews",
    "ViewOrders",
    "ViewProfile",
    "ViewQuote",
    "ViewResearch",
  ]);
  assert.match(elements["status-title"].textContent, /Connected/);
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(
    channelListeners.map(({ id, type }) => [id, type]),
    [
      ["fdc3.channel.1", "fdc3.instrument"],
      ["conxian.quotes", "fdc3.instrument"],
    ]
  );

  const result = await listeners.StartPayment(payment);

  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/fdc3/payments");
  assert.equal(calls[0].init.method, "POST");
  assert.deepEqual(JSON.parse(calls[0].init.body), payment);
  assert.equal(result.type, "fdc3.transactionResult");
  assert.equal(result.status, "Created");
  assert.match(elements.log.textContent, /StartPayment/);
});

test("connector page rejects an invalid fdc3.payment before calling the Gateway", async () => {
  const { listeners, calls } = await loadConnector();

  const result = await listeners.StartPayment({
    type: "fdc3.payment",
    amount: 0,
    currency: "zar",
  });

  assert.equal(calls.length, 0);
  assert.equal(result.type, "fdc3.transactionResult");
  assert.equal(result.status, "Failed");
  assert.match(result.message, /Invalid fdc3\.payment/);
});

test("connector page surfaces a Gateway failure as a failed transaction result", async () => {
  const { listeners } = await loadConnector({
    fetchImpl: async () => ({
      ok: false,
      async json() {
        return { type: "fdc3.transactionResult", status: "Failed", message: "upstream" };
      },
    }),
  });

  const result = await listeners.StartPayment(payment);
  assert.equal(result.type, "fdc3.transactionResult");
  assert.equal(result.status, "Failed");
  assert.equal(result.message, "upstream");
});

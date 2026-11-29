import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import worker, { APP_ID, APP_URL } from "./worker.mjs";

const base = "https://app.conxian-labs.com";

async function startMockGateway(handler) {
  const server = http.createServer(handler);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address();
  return {
    url: `http://127.0.0.1:${port}/api/v1/ingress/fdc3/payment`,
    close: () => new Promise((resolve) => server.close(resolve)),
  };
}

test("serves the FDC3 connector web app", async () => {
  const response = await worker.fetch(new Request(`${base}/fdc3`), {});
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type"), /text\/html/);
  const body = await response.text();
  assert.match(body, /Conxian Connector/);
  assert.match(body, /fdc3Ready/);
  assert.match(body, new RegExp(APP_ID.replace(".", "\\.")));
});

test("serves a standards-shaped App Directory record", async () => {
  const response = await worker.fetch(new Request(`${base}/fdc3/appd.json`), {});
  assert.equal(response.status, 200);
  const body = await response.json();
  const app = body.applications[0];

  assert.equal(app.appId, APP_ID);
  assert.equal(app.version, "0.2.0");
  assert.equal(app.type, "web");
  assert.equal(app.details.url, APP_URL);
  assert.match(app.fdc3Version, /^>=2\.2 <4\.0$/);
  assert.deepEqual(app.interop.intents.listensFor.StartPayment.contexts, [
    "fdc3.payment",
  ]);
  assert.equal(
    app.interop.intents.listensFor.StartPayment.resultType,
    "fdc3.transactionResult"
  );
  assert.equal(app.interop.intents.listensFor.GetUser, undefined);
  for (const intent of [
    "ViewChart",
    "ViewNews",
    "ViewResearch",
    "ViewContact",
    "ViewProfile",
  ]) {
    assert.ok(
      app.interop.intents.listensFor[intent],
      `${intent} must be declared as listened for`
    );
  }
  assert.equal(app.interop.intents.raises, undefined);
  assert.deepEqual(app.interop.userChannels.listensFor, ["fdc3.instrument"]);
  assert.equal(app.interop.userChannels.broadcasts, undefined);
  assert.deepEqual(app.interop.appChannels[0].listensFor, [
    "fdc3.instrument",
  ]);
  assert.equal(app.interop.appChannels[0].broadcasts, undefined);
});

test("serves App Directory collection and record aliases", async () => {
  const collection = await worker.fetch(new Request(`${base}/v2/apps`), {});
  assert.equal(collection.status, 200);
  assert.equal((await collection.json()).applications[0].appId, APP_ID);

  const record = await worker.fetch(
    new Request(`${base}/v2/apps/${APP_ID}`),
    {}
  );
  assert.equal(record.status, 200);
  assert.equal((await record.json()).appId, APP_ID);
});

test("redirects the bare host to the connector", async () => {
  const response = await worker.fetch(new Request(`${base}/`), {});
  assert.equal(response.status, 302);
  assert.equal(response.headers.get("location"), APP_URL);
});

test("reports health", async () => {
  const response = await worker.fetch(new Request(`${base}/health`), {});
  assert.equal(response.status, 200);
  assert.equal((await response.json()).status, "ok");
});

test("fails payment closed when no Gateway endpoint is configured", async () => {
  const response = await worker.fetch(
    new Request(`${base}/fdc3/payments`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ type: "fdc3.payment" }),
    }),
    {}
  );
  assert.equal(response.status, 501);
  const body = await response.json();
  assert.equal(body.type, "fdc3.transactionResult");
  assert.equal(body.status, "Failed");
});

test("forwards StartPayment to a configured Gateway with bearer auth", async () => {
  let received;
  const gateway = await startMockGateway((request, response) => {
    const chunks = [];
    request.on("data", (chunk) => chunks.push(chunk));
    request.on("end", () => {
      received = {
        method: request.method,
        authorization: request.headers.authorization,
        contentType: request.headers["content-type"],
        body: Buffer.concat(chunks).toString("utf8"),
      };
      response.writeHead(200, { "content-type": "application/json" });
      response.end(
        JSON.stringify({
          type: "fdc3.transactionResult",
          status: "Created",
          message: "translated",
        })
      );
    });
  });

  try {
    const payment = { type: "fdc3.payment", amount: 12.5, currency: "ZAR" };
    const response = await worker.fetch(
      new Request(`${base}/fdc3/payments`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payment),
      }),
      {
        CONXIAN_GATEWAY_FDC3_PAYMENT_URL: gateway.url,
        CONXIAN_GATEWAY_FDC3_PAYMENT_TOKEN: "gateway-token",
      }
    );

    assert.equal(response.status, 200);
    assert.equal((await response.json()).status, "Created");
    assert.equal(received.method, "POST");
    assert.equal(received.authorization, "Bearer gateway-token");
    assert.match(received.contentType, /application\/json/);
    assert.deepEqual(JSON.parse(received.body), payment);
  } finally {
    await gateway.close();
  }
});

test("preserves a Gateway fdc3.transactionResult failure", async () => {
  const gateway = await startMockGateway((_request, response) => {
    response.writeHead(400, { "content-type": "application/json" });
    response.end(
      JSON.stringify({
        type: "fdc3.transactionResult",
        status: "Failed",
        message: "creditor.account is required",
      })
    );
  });

  try {
    const response = await worker.fetch(
      new Request(`${base}/fdc3/payments`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ type: "fdc3.payment" }),
      }),
      { CONXIAN_GATEWAY_FDC3_PAYMENT_URL: gateway.url }
    );

    assert.equal(response.status, 400);
    const body = await response.json();
    assert.equal(body.type, "fdc3.transactionResult");
    assert.equal(body.status, "Failed");
    assert.match(body.message, /creditor\.account/);
  } finally {
    await gateway.close();
  }
});

test("returns 404 for unknown routes", async () => {
  const response = await worker.fetch(new Request(`${base}/unknown`), {});
  assert.equal(response.status, 404);
});

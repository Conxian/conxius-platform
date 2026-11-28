import test from "node:test";
import assert from "node:assert/strict";
import worker, { APP_ID, APP_URL } from "./worker.mjs";

const base = "https://app.conxian-labs.com";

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

test("returns 404 for unknown routes", async () => {
  const response = await worker.fetch(new Request(`${base}/unknown`), {});
  assert.equal(response.status, 404);
});

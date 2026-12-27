import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import test, { type TestContext } from "node:test";
import { ControllerSilent } from "../src/errors.ts";
import { ControllerLink } from "../src/link.ts";
import { park } from "./helpers.ts";

async function controller(t: TestContext, codes: number[]) {
  const heard: string[] = [];
  const server = createServer(async (request, response) => {
    let body = "";
    for await (const part of request) body += part;
    heard.push(`${request.method} ${request.url} ${body}`);
    response.writeHead(codes.shift() ?? 500, { connection: "close" }).end();
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => server.close());
  return { heard, there: park("a", { controller: `http://127.0.0.1:${(server.address() as AddressInfo).port}` }) };
}

test("a set point is tried three times at most", async (t) => {
  const { heard, there } = await controller(t, [500, 204, 500, 500, 500]);
  await new ControllerLink().set(there, 0);
  assert.deepEqual(heard.splice(0), ['PUT /set-point {"kw":0}', 'PUT /set-point {"kw":0}']);
  await assert.rejects(new ControllerLink().set(there, null), ControllerSilent);
  assert.equal(heard.length, 3);
});

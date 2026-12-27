#!/usr/bin/env node
import { createServer } from "node:http";
import { setTimeout as sleep } from "node:timers/promises";
import { createApp } from "../src/api/app.js";
import { readUsers } from "../src/api/users.js";
import { runAutoRelease } from "../src/auto/run.js";
import { connectLamp } from "../src/lamp.js";
import { log } from "../src/log.js";
import { Store } from "../src/store.js";

const store = new Store();
const lamp = connectLamp(process.env.LABDESK_LAMP);
const app = createApp({ store, users: readUsers(process.env.LABDESK_USERS), clock: Date.now });

createServer(async (request, response) => {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  const token = request.headers.authorization?.replace("Bearer ", "");
  let answer;
  try {
    answer = await app.handle({ method: request.method, path: request.url, token, body: Buffer.concat(chunks).toString() });
  } catch (error) {
    log.error(`${request.method} ${request.url}`, error);
    answer = { status: 500, body: { error: "something went wrong" } };
  }
  response.writeHead(answer.status, { "content-type": "application/json" });
  response.end(JSON.stringify(answer.body));
}).listen(Number(process.env.LABDESK_PORT ?? 8080));

// One run after the other: the next one starts a minute after the last has ended.
for (;;) {
  try {
    const list = await runAutoRelease({ store, lamp, log }, Date.now());
    if (list.length > 1) log.info(list.join("\n"));
  } catch (error) {
    log.error("the run broke off", error);
  }
  await sleep(60_000);
}

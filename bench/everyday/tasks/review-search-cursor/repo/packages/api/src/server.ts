/** Puts the API on the network. */
import { createServer } from "node:http";
import { createApp } from "./app.ts";
import { openCatalog } from "./catalog.ts";
import { readConfig } from "./config.ts";
import { agreementsFromFile, Visibility } from "./visibility.ts";

const config = readConfig(process.env);
const app = createApp({
  ...config,
  db: openCatalog(config.catalogFile),
  visibility: new Visibility(agreementsFromFile()),
});

createServer((request, response) => {
  let answer;
  try {
    answer = app({
      method: request.method ?? "GET",
      url: request.url ?? "/",
      address: request.socket.remoteAddress ?? "",
    });
  } catch (error) {
    console.error(error);
    answer = { status: 500, headers: {}, body: { error: { code: "internal", message: "Something broke on our side." } } };
  }
  response.writeHead(answer.status, { "content-type": "application/json; charset=utf-8", ...answer.headers });
  response.end(JSON.stringify(answer.body));
}).listen(config.port, () => {
  console.log(`listening on port ${config.port}`);
});

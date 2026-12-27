import { type IncomingMessage, type Server, createServer } from "node:http";
import { type Answer, answerTo, status } from "./answers.ts";
import type { Dispatcher } from "./dispatcher.ts";
import { BadOrder, UnknownConnection } from "./errors.ts";
import type { OrderBook } from "./orders.ts";
import type { Registry } from "./parks.ts";
import type { Sender } from "./sender.ts";
import { parseOrder } from "./validate.ts";

const LONGEST_BODY = 64 * 1024;

export interface Parts {
  registry: Registry;
  orders: OrderBook;
  sender: Sender;
  dispatcher: Dispatcher;
  now: () => Date;
}

/** Takes an order in, sends what follows from it, and returns the answer for the operator. */
export async function receive(parts: Parts, text: string): Promise<Answer> {
  const order = parseOrder(text);
  const connection = parts.registry.connection(order.connection);
  if (!parts.orders.take(order)) return answerTo(order, []); // came late or twice (ORD-5)
  return answerTo(order, await parts.dispatcher.round(connection, parts.now()));
}

export function createGridhandServer(parts: Parts): Server {
  return createServer(async (request, response) => {
    const reply = (code: number, body: unknown) => {
      response.writeHead(code, { "content-type": "application/json" });
      response.end(JSON.stringify(body));
    };
    try {
      if (request.method === "GET" && request.url === "/status") {
        reply(200, status(parts.registry, parts.orders, parts.sender, parts.now()));
      } else if (request.method === "POST" && request.url === "/orders") {
        reply(200, await receive(parts, await bodyOf(request)));
      } else {
        reply(404, { error: "there is no such address" });
      }
    } catch (error) {
      const code = error instanceof BadOrder ? 400 : error instanceof UnknownConnection ? 404 : 500;
      reply(code, { error: (error as Error).message });
    }
  });
}

async function bodyOf(request: IncomingMessage): Promise<string> {
  const parts: Buffer[] = [];
  let length = 0;
  for await (const part of request) {
    length += part.length;
    if (length > LONGEST_BODY) throw new BadOrder("the message is too long");
    parts.push(part);
  }
  return Buffer.concat(parts).toString("utf8");
}

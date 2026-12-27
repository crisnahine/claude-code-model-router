import { RequestError } from "../errors.js";
import * as orders from "./orders.js";
import * as reports from "./reports.js";

const ROUTES = [
  ["GET", /^\/orders$/, orders.listOrders],
  ["POST", /^\/orders$/, orders.orderByHand],
  ["POST", /^\/orders\/(O-\d+)\/approve$/, orders.approve],
  ["POST", /^\/orders\/(O-\d+)\/cancel$/, orders.cancel],
  ["POST", /^\/orders\/(O-\d+)\/change$/, orders.changeKilos],
  ["POST", /^\/orders\/(O-\d+)\/receive$/, orders.receiveGoods],
  ["POST", /^\/invoices$/, reports.checkInvoice],
  ["GET", /^\/stock\/([a-z-]+)$/, reports.stockOf],
];

/** The API as a function of a request: `services` has the store, the mailer and the clock. */
export function createApp(services) {
  return async function handle({ method, path, user = null, query = {}, body = {} }) {
    for (const [verb, pattern, route] of ROUTES) {
      const match = verb === method && pattern.exec(path);
      if (!match) continue;
      try {
        return { status: 200, body: await route(services, { user, query, body, id: match[1] }) };
      } catch (error) {
        if (!(error instanceof RequestError)) throw error;
        return { status: error.status, body: { error: error.message } };
      }
    }
    return { status: 404, body: { error: `no such route: ${method} ${path}` } };
  };
}

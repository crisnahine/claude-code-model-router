import { orderMail } from "../mail.js";
import { changeOrder, createOrder } from "../orders.js";
import { valueOf } from "../prices.js";
import { SETTINGS } from "../settings.js";
import { supplierOf, termsOf } from "../suppliers.js";
import { deliveriesAfter, linesFor } from "./plan.js";
import { reportMail } from "./report.js";

/** The run of a night: makes the orders, sends those that may go and mails purchasing what it did (docs/ordering.md). */
export async function reorder({ store, mailer, clock }) {
  const today = clock.now().toISOString().slice(0, 10);
  const report = { day: today, made: [], waiting: [], tooSmall: [], sent: [], notSent: [], failed: [] };
  await makeOrders(store, today, report);
  await sendOrders(store, mailer, clock, report);
  await mailer.send(reportMail(report, SETTINGS.purchasingMail));
  return report;
}

async function makeOrders(store, today, report) {
  const items = await store.all("items");
  const bakeries = await store.all("bakeries");
  for (const id of [...new Set(items.map((item) => item.supplier))].sort()) {
    try {
      const terms = termsOf(await supplierOf(store, id));
      const theirs = items.filter((item) => item.supplier === id);
      for (const bakery of bakeries) await makeOrder(store, bakery.id, id, theirs, terms, today, report);
    } catch (error) {
      // One supplier with a mistake in its data mustn't leave the bakeries without flour from the others.
      report.failed.push({ supplier: id, reason: error.message });
    }
  }
}

async function makeOrder(store, bakery, supplier, items, terms, today, report) {
  const lines = await linesFor(store, bakery, items, today, terms);
  if (lines.length === 0) return;
  const value = valueOf({ lines });
  if (value < terms.minOrderCents) {
    report.tooSmall.push({ bakery, supplier, value });
    return;
  }
  const status = value > terms.approvalCents ? "waiting" : "approved";
  const { first: deliveryDay } = deliveriesAfter(today, terms);
  const order = await createOrder(store, { bakery, supplier, deliveryDay, lines, status, created: today });
  report.made.push(order.id);
  if (status === "waiting") report.waiting.push(order.id);
}

/** Sends what is approved, one order after the other: the mail server takes a single connection from us. */
async function sendOrders(store, mailer, clock, report) {
  const approved = (await store.all("orders")).filter((order) => order.status === "approved");
  for (const order of approved) {
    try {
      const supplier = await supplierOf(store, order.supplier);
      mailer.send(orderMail(order, supplier));
    } catch (error) {
      report.notSent.push({ order: order.id, reason: error.message });
      continue;
    }
    await changeOrder(store, order.id, ["approved"], (sent) => {
      sent.status = "sent";
      sent.sentAt = clock.now().toISOString();
    });
    report.sent.push(order.id);
  }
}

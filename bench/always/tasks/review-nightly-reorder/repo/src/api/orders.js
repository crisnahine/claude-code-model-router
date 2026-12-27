import { RequestError } from "../errors.js";
import { orderMail } from "../mail.js";
import { changeOrder, createOrder, orderOf, requireKilos } from "../orders.js";
import { centsPerKg } from "../prices.js";
import { receive } from "../receiving.js";
import { supplierOf } from "../suppliers.js";
import { isDay, localDay } from "../time.js";
import { requireBakery, requirePurchasing } from "./rights.js";

/** GET /orders: those of the own bakery for a head baker, all for purchasing. `status` picks one state. */
export async function listOrders({ store }, { user, query }) {
  const orders = await store.all("orders");
  return orders
    .filter((order) => user?.role === "purchasing" || (user?.role === "head-baker" && order.bakery === user.bakery))
    .filter((order) => query.status === undefined || order.status === query.status);
}

/** POST /orders: an order by hand for one item. It goes to the supplier at once, without approval. */
export async function orderByHand({ store, mailer, clock }, { user, body }) {
  requireBakery(user, body.bakery);
  const item = await store.get("items", body.item);
  if (item === undefined) throw new RequestError(400, `no such item: ${body.item}`);
  requireKilos(body.kg);
  if (!isDay(body.deliveryDay)) throw new RequestError(400, `not a day: ${body.deliveryDay}`);
  const supplier = await supplierOf(store, item.supplier);
  const order = await createOrder(store, {
    bakery: body.bakery,
    supplier: supplier.id,
    deliveryDay: body.deliveryDay,
    lines: [{ item: item.id, kg: body.kg, centsPerKg: centsPerKg(item, body.kg) }],
    status: "approved",
    created: localDay(clock.now()),
  });
  await mailer.send(orderMail(order, supplier));
  return changeOrder(store, order.id, ["approved"], (sent) => {
    sent.status = "sent";
    sent.sentAt = clock.now().toISOString();
  });
}

/** POST /orders/:id/approve: the next run sends it then. */
export async function approve({ store }, { user, id }) {
  requirePurchasing(user);
  return changeOrder(store, id, ["waiting"], (order) => {
    order.status = "approved";
    order.approvedBy = user.name;
  });
}

/** POST /orders/:id/change: other kilos for one item, 0 to take it out, as long as the order waits. */
export async function changeKilos({ store }, { id, body }) {
  requireKilos(body.kg, 0);
  const item = await store.get("items", body.item);
  return changeOrder(store, id, ["waiting"], (order) => {
    const line = order.lines.find((one) => one.item === body.item);
    if (line === undefined) throw new RequestError(400, `${id} has no ${body.item}`);
    if (body.kg === 0) {
      order.lines = order.lines.filter((one) => one !== line);
    } else {
      line.kg = body.kg;
      line.centsPerKg = centsPerKg(item, body.kg);
    }
    if (order.lines.length === 0) order.status = "cancelled";
  });
}

/** POST /orders/:id/cancel: for an order that hasn't gone to the supplier. */
export async function cancel({ store }, { user, id }) {
  requireBakery(user, (await orderOf(store, id)).bakery);
  return changeOrder(store, id, ["waiting", "approved"], (order) => {
    order.status = "cancelled";
  });
}

/** POST /orders/:id/receive: goods that have arrived. */
export async function receiveGoods({ store }, { user, id, body }) {
  requireBakery(user, (await orderOf(store, id)).bakery);
  return receive(store, id, body);
}

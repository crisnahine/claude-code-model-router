import { RequestError } from "./errors.js";

/** The states in which the goods of an order are still to come. */
const OPEN = ["waiting", "approved", "sent", "part-delivered"];

/** Saves a new order. Its lines have an item, the kilos and the cents per kilo. */
export async function createOrder(store, { bakery, supplier, deliveryDay, lines, status, created }) {
  const order = {
    id: await store.nextId("O"),
    bakery,
    supplier,
    status,
    created,
    deliveryDay,
    lines: lines.map((line) => ({ ...line, received: 0 })),
  };
  await store.put("orders", order);
  return order;
}

/** Refuses what isn't a number of kilos of at least `least`, or above 0. */
export function requireKilos(kg, least = Number.MIN_VALUE) {
  if (!Number.isFinite(kg) || kg < least) throw new RequestError(400, `not a number of kilos: ${kg}`);
}

export async function orderOf(store, id) {
  const order = await store.get("orders", id);
  if (order === undefined) throw new RequestError(404, `no such order: ${id}`);
  return order;
}

/** The kilos of an item that are ordered for a bakery and haven't arrived yet. */
export async function stillToCome(store, bakery, item) {
  const orders = await store.all("orders");
  return orders
    .filter((order) => order.bakery === bakery && OPEN.includes(order.status))
    .flatMap((order) => order.lines)
    .filter((line) => line.item === item)
    .reduce((sum, line) => sum + line.kg, 0);
}

/** Changes an order that is in one of the states `from`. In any other it stays as it is and the caller hears why. */
export async function changeOrder(store, id, from, change) {
  const order = await orderOf(store, id);
  if (!from.includes(order.status)) throw new RequestError(409, `${id} is ${order.status}`);
  change(order);
  await store.put("orders", order);
  return order;
}

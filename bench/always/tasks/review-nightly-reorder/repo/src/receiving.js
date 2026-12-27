import { RequestError } from "./errors.js";
import { changeOrder, requireKilos } from "./orders.js";

/** Books goods that have arrived: into the stock of the bakery and off the order. More than was ordered is fine. */
export async function receive(store, id, { item, kg }) {
  requireKilos(kg);
  const order = await changeOrder(store, id, ["sent", "part-delivered"], (changed) => {
    const line = changed.lines.find((one) => one.item === item);
    if (line === undefined) throw new RequestError(400, `${id} has no ${item}`);
    line.received += kg;
    const complete = changed.lines.every((one) => one.received >= one.kg);
    changed.status = complete ? "delivered" : "part-delivered";
  });
  const key = `${order.bakery}/${item}`;
  const stock = (await store.get("stock", key)) ?? { id: key, kg: 0 };
  await store.put("stock", { ...stock, kg: stock.kg + kg });
  return order;
}

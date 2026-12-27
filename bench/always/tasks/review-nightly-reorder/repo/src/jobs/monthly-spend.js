import { addDays, localDay } from "../time.js";
import { euros } from "../mail.js";
import { SETTINGS } from "../settings.js";

/** What we owe each supplier for the goods of the month that has just ended, by the day of delivery. */
export async function monthlySpend({ store, mailer, clock }) {
  const today = localDay(clock.now());
  const month = addDays(`${today.slice(0, 7)}-01`, -1).slice(0, 7);
  const spent = new Map();
  for (const order of await store.all("orders")) {
    if (!order.deliveryDay.startsWith(month)) continue;
    const cents = Math.round(order.received * order.centsPerKg);
    spent.set(order.supplier, (spent.get(order.supplier) ?? 0) + cents);
  }
  const rows = [...spent].filter(([, cents]) => cents > 0).sort(([a], [b]) => (a < b ? -1 : 1));
  const text = rows.map(([supplier, cents]) => `${supplier}  ${euros(cents)}`).join("\n");
  await mailer.send({ to: SETTINGS.purchasingMail, subject: `Goods received in ${month}`, text: text || "Nothing." });
  return Object.fromEntries(rows);
}

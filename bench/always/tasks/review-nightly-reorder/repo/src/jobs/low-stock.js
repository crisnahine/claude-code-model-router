import { SETTINGS } from "../settings.js";

/** Tells purchasing what is below half of its `safetyKg`, whatever is on its way. */
export async function lowStock({ store, mailer }) {
  const lines = [];
  for (const bakery of await store.all("bakeries")) {
    for (const item of await store.all("items")) {
      const kg = (await store.get("stock", `${bakery.id}/${item.id}`))?.kg ?? 0;
      if (kg < (item.safetyKg ?? 0) / 2) lines.push(`${bakery.id}: ${item.id}, ${kg} kg`);
    }
  }
  if (lines.length > 0) {
    await mailer.send({ to: SETTINGS.purchasingMail, subject: "Low stock", text: lines.join("\n") });
  }
  return lines;
}

import { addDays, weekday } from "./time.js";

const WEEKS = 4;
const SUNDAY = 7;

/** The kilos of an item that a bakery is likely to use on a day: the mean of that weekday in the last four weeks. */
export async function expectedUse(store, bakery, item, day, today) {
  if (weekday(day) === SUNDAY) return 0; // nobody bakes on Sundays
  // The last day of that weekday before today, however far ahead the day is.
  let back = addDays(day, -7);
  while (back >= today) back = addDays(back, -7);
  const found = [];
  for (let week = 0; week < WEEKS; week += 1) {
    const record = await store.get("usage", `${bakery}/${item}/${addDays(back, -7 * week)}`);
    // A day without a record says nothing, and a day with 0 kg says that none was used.
    if (record?.kg != null) found.push(record.kg);
  }
  return found.length === 0 ? 0 : found.reduce((sum, kg) => sum + kg, 0) / found.length;
}

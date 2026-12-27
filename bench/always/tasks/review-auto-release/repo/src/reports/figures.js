import { AUTO } from "../results/service.js";
import { HELD, isOut } from "../results/states.js";

const DAY = 86_400_000;

function median(numbers) {
  const sorted = numbers.toSorted((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

const groups = (items, key) => Object.entries(Object.groupBy(items, key));

/** The figures of the day that starts at `day` (docs/results.md, section 4). */
export async function figures(store, day) {
  const out = await store.results((result) => isOut(result) && result.releasedAt >= day && result.releasedAt < day + DAY);
  const held = await store.results((result) => result.status === HELD);
  const waits = [];
  for (const result of out) {
    const sample = await store.sample(result.sample);
    waits.push({ test: result.test, minutes: (result.releasedAt - sample.receivedAt) / 60_000 });
  }
  return {
    out: out.length,
    // A result that was corrected later went out automatically all the same.
    automatically: out.filter((result) => result.releasedBy === AUTO).length,
    held: Object.fromEntries(groups(held, (result) => result.reason).map(([reason, results]) => [reason, results.length])),
    minutes: Object.fromEntries(groups(waits, (wait) => wait.test).map(([test, all]) => [test, Math.round(median(all.map((wait) => wait.minutes)))])),
  };
}

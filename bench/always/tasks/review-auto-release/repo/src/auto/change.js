import { isOut } from "../results/states.js";
import { readValue } from "../values.js";

const HOUR = 3_600_000;

/** The number of the last time (docs/auto-release.md, 2.8), or null. */
async function lastNumber(store, result, now) {
  const history = await store.history(result.patient, result.test);
  const numbers = history
    .filter((earlier) => earlier.id < result.id && isOut(earlier) && now - earlier.releasedAt <= 72 * HOUR)
    .map((earlier) => readValue(earlier.value))
    .filter((read) => read !== null && read.sign === "");
  return numbers.at(-1)?.number ?? null;
}

/** Whether a number is more than `delta` percent away from the last one. */
export async function changedTooMuch(store, result, number, delta, now) {
  if (!delta) return false;
  const last = await lastNumber(store, result, now);
  if (last === null) return false;
  // In whole thousandths, because 3.4 is 15.000000000000002 percent less than 4 otherwise. After a 0 every other number is too much.
  const [before, after] = [last, number].map((n) => Math.round(n * 1000));
  return Math.abs(after - before) * 100 > before * delta;
}

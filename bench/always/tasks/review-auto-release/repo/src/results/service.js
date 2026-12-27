import { Refused } from "../errors.js";
import { readValue } from "../values.js";
import { AUTO_RELEASED, CORRECTED, HELD, isWaiting, RELEASED } from "./states.js";

/** Who released what went out by itself (docs/auto-release.md, section 5). */
export const AUTO = "auto";

async function load(store, id) {
  const result = await store.result(id);
  if (!result) throw new Refused(404, `there is no result ${id}`);
  return result;
}

async function letOut(store, result, changes, now) {
  const next = { ...result, ...changes, reason: null, releasedAt: now };
  await store.save(next);
  await store.addNotice({ ward: next.ward, result: next.id, value: next.value, at: now });
  return next;
}

/** A person releases a result. */
export async function release(store, id, person, now) {
  const result = await load(store, id);
  if (!isWaiting(result)) throw new Refused(409, `result ${id} is ${result.status}`);
  return letOut(store, result, { status: RELEASED, releasedBy: person }, now);
}

/** Automatic release lets a result go out. */
export async function autoRelease(store, result, now) {
  return letOut(store, result, { status: AUTO_RELEASED, releasedBy: AUTO }, now);
}

/** Automatic release leaves a result for a person. */
export async function hold(store, result, reason) {
  const next = { ...result, status: HELD, reason };
  await store.save(next);
  return next;
}

/** A person changes the value of a result that the ward has already. */
export async function correct(store, id, value, person, now) {
  const result = await load(store, id);
  if (result.status !== RELEASED && result.status !== CORRECTED) {
    throw new Refused(409, `result ${id} is ${result.status}`);
  }
  if (typeof value !== "string" || (!readValue(value) && !/^[A-Z]{2,12}$/.test(value))) throw new Refused(400, `${value} is no value`);
  const next = {
    ...result,
    status: CORRECTED,
    value,
    history: [...result.history, { value: result.value, by: person, at: now }],
  };
  await store.save(next);
  await store.addNotice({ ward: next.ward, result: next.id, value: next.value, at: now });
  return next;
}

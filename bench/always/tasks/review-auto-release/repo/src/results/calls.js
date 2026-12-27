import { isCritical } from "../tests.js";

/** Put a new result on the phone list when it's critical (docs/results.md, section 3). */
export async function callWhenCritical(store, result, now) {
  if (!isCritical(result.test, result.value)) return;
  await store.addCall({ result: result.id, ward: result.ward, test: result.test, value: result.value, at: now });
}

import { isOut } from "../results/states.js";

/** What a ward can see (docs/results.md, 1.3), the newest first. */
export async function wardList(store, ward) {
  const results = await store.results((result) => result.ward === ward && isOut(result));
  return results
    .sort((a, b) => b.releasedAt - a.releasedAt || b.id - a.id)
    .map(({ id, sample, patient, test, value, status, releasedAt }) => ({
      id,
      sample,
      patient,
      test,
      value,
      corrected: status === "corrected",
      releasedAt,
    }));
}

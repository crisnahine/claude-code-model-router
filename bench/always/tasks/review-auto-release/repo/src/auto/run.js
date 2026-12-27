import { autoRelease, hold } from "../results/service.js";
import { HELD, RECEIVED } from "../results/states.js";
import { reasonToHold } from "./decide.js";

// The printer's list has 200 lines, and one of them is the heading.
const MOST = 199;

/** Decide about one sample and return its line for the list. */
async function decide(store, sample, now) {
  const results = await store.resultsOfSample(sample);
  if (results.some((result) => result.status !== RECEIVED)) return `${sample}: a person was faster`;

  const reasons = [];
  for (const result of results) {
    const reason = await reasonToHold(store, result, now);
    if (reason) {
      await hold(store, result, reason);
      reasons.push(`${result.test} ${reason}`);
    } else {
      await autoRelease(store, result, now);
    }
  }
  return reasons.length ? `${sample}: held, ${reasons.join(", ")}` : `${sample}: released`;
}

/**
 * One run of automatic release (docs/auto-release.md, section 1).
 * @returns {Promise<string[]>} the list for the printer
 */
export async function runAutoRelease({ store, lamp, log }, now) {
  const list = [`Automatic release, ${new Date(now).toISOString()}`];
  const samples = await store.transaction(async () => {
    const { autoRelease: on } = await store.settings();
    return on ? store.takeFromQueue(MOST) : null;
  });
  if (!samples) return list;

  for (const sample of samples) {
    try {
      list.push(await store.transaction(() => decide(store, sample, now)));
    } catch (error) {
      log.error(`automatic release of ${sample}`, error);
      list.push(`${sample}: went wrong, see the log`);
    }
  }

  const held = await store.transaction(() => store.results((result) => result.status === HELD));
  lamp.show(held.length).catch(() => {});
  return list;
}

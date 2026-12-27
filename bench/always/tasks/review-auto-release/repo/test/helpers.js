import { createApp } from "../src/api/app.js";
import { registerSample, takeMessage } from "../src/intake/intake.js";
import { Store } from "../src/store.js";

export const START = Date.parse("2026-12-07T08:00:00Z");
export const MINUTE = 60_000;
export const HOUR = 60 * MINUTE;

const USERS = new Map([
  ["t-lab", { name: "Ivo", role: "lab" }],
  ["t-lead", { name: "Maren", role: "lead" }],
  ["t-ward", { name: "Ward 4", role: "ward", ward: "surgery" }],
]);

/** A laboratory with a clock of its own. */
export function laboratory() {
  const store = new Store();
  const lab = { store, now: START, samples: 0 };
  const app = createApp({ store, users: USERS, clock: () => lab.now });
  lab.call = (token, method, path, body) =>
    app.handle({ method, path, token, body: typeof body === "string" ? body : JSON.stringify(body ?? {}) });
  /** A sample with its results as `TEST value flag`, all of them from the analyser A1. */
  lab.bring = async (patient, ward, ...results) => {
    lab.samples += 1;
    const id = `T-${lab.samples}`;
    const rows = results.map((text) => text.split(" "));
    await registerSample(store, { id, patient, ward, tests: rows.map(([test]) => test) }, lab.now);
    for (const [test, value, flag = ""] of rows) await takeMessage(store, `RES|A1|${id}|${test}|${value}|${flag}`, lab.now);
    return store.resultsOfSample(id);
  };
  return lab;
}

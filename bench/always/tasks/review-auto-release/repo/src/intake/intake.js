import { Refused } from "../errors.js";
import { callWhenCritical } from "../results/calls.js";
import { RECEIVED } from "../results/states.js";
import { readMessage } from "./message.js";

export async function registerSample(store, { id, patient, ward, tests }, now) {
  await store.addSample({ id, patient, ward, tests, receivedAt: now });
}

async function takeResult(store, message, now) {
  const sample = await store.sample(message.sample);
  if (!sample) throw new Refused(404, `there is no sample ${message.sample}`);
  if (!sample.tests.includes(message.test)) throw new Refused(409, `nobody asked for ${message.test} of ${sample.id}`);
  const there = await store.resultsOfSample(sample.id);
  if (there.some((result) => result.test === message.test)) throw new Refused(409, `${sample.id} has a result for ${message.test}`);
  const result = await store.addResult({
    sample: sample.id,
    patient: sample.patient,
    ward: sample.ward,
    test: message.test,
    analyser: message.analyser,
    value: message.value,
    flag: message.flag,
    status: RECEIVED,
    reason: null,
    receivedAt: now,
    releasedAt: null,
    releasedBy: null,
    history: [],
  });
  await callWhenCritical(store, result, now);
  if (there.length + 1 === sample.tests.length) await store.enqueue(sample.id);
}

/** Take one message of an analyser. */
export async function takeMessage(store, line, now) {
  const message = readMessage(line);
  if (message.kind === "result") return takeResult(store, message, now);
  return store.addControl({ analyser: message.analyser, test: message.test, passed: message.passed, at: now });
}

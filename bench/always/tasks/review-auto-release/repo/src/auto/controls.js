const HOUR = 3_600_000;

/** Whether the last control of a test on an analyser came out right, and is no older than 24 hours. */
export async function controlPassed(store, analyser, test, now) {
  const last = await store.lastControl(analyser, test);
  return last !== null && last.passed && now - last.at <= 24 * HOUR;
}

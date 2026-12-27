/** The general rules: from `low` to `high`, and at most `delta` percent away from the last result. */
const GENERAL = {
  K: { low: 3.5, high: 5.1, delta: 15 },
  NA: { low: 135, high: 146, delta: 5 },
  GLU: { low: 3.9, high: 7.8, delta: 0 },
  HB: { low: 115, high: 175, delta: 12 },
  CREA: { low: 45, high: 104, delta: 25 },
  CRP: { low: 0, high: 5, delta: 0 },
};

/** What a ward has instead (docs/auto-release.md, section 4). */
const OF_WARD = {
  dialysis: { K: { high: 5.9, delta: 40 }, CREA: { high: 550, delta: 60 } },
  oncology: { HB: { low: 85, delta: 20 } },
  thyroid: { TSH: { low: 0.4, high: 4.2, delta: 0 } },
};

/** The rule for a test on a ward, or null when there is none. */
export function ruleFor(test, ward) {
  const general = GENERAL[test];
  const own = OF_WARD[ward]?.[test];
  if (!own) return general ?? null;
  return Object.assign(general ?? {}, own);
}

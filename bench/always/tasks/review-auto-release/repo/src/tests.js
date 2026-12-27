import { readValue } from "./values.js";

/** Our tests, with the limits from which on somebody has to phone the ward (docs/results.md, section 3). */
export const TESTS = {
  K: { name: "Potassium", unit: "mmol/L", critical: { low: 2.8, high: 6.2 } },
  NA: { name: "Sodium", unit: "mmol/L", critical: { low: 120, high: 160 } },
  GLU: { name: "Glucose", unit: "mmol/L", critical: { low: 2.5, high: 25 } },
  HB: { name: "Hemoglobin", unit: "g/L", critical: { low: 70 } },
  CREA: { name: "Creatinine", unit: "µmol/L", critical: { high: 600 } },
  CRP: { name: "C-reactive protein", unit: "mg/L" },
  TSH: { name: "Thyrotropin", unit: "mU/L" },
};

/** Whether a value is at a critical limit or beyond it. A sign doesn't matter, and a word is never critical. */
export function isCritical(test, value) {
  const read = readValue(value);
  const { low = -Infinity, high = Infinity } = TESTS[test].critical ?? {};
  return read !== null && !(read.number > low && read.number < high);
}

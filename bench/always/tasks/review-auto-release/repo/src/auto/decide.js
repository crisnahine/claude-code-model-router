import { isCritical } from "../tests.js";
import { readValue } from "../values.js";
import { changedTooMuch } from "./change.js";
import { controlPassed } from "./controls.js";
import { ruleFor } from "./rules.js";

/** Why a result can't go out by itself (docs/auto-release.md, section 2), or null when it can. */
export async function reasonToHold(store, result, now) {
  const rule = ruleFor(result.test, result.ward);
  if (!rule) return "no-rule";
  if (result.flag !== "") return "flag";
  if (!controlPassed(store, result.analyser, result.test, now)) return "control";

  const value = readValue(result.value);
  if (value === null) return "no-number";
  if (isCritical(result.test, result.value)) return "critical";
  if (value.number < rule.low || value.number > rule.high) return "range";
  if (await changedTooMuch(store, result, value.number, rule.delta, now)) return "change";
  return null;
}

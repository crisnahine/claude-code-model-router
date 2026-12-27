export const RECEIVED = "received";
export const HELD = "held";
export const RELEASED = "released";
export const AUTO_RELEASED = "auto-released";
export const CORRECTED = "corrected";

/** Whether the ward has the result (docs/results.md, 1.3). */
export function isOut(result) {
  return [RELEASED, AUTO_RELEASED, CORRECTED].includes(result.status);
}

/** Whether the result waits for a person in the laboratory. */
export function isWaiting(result) {
  return result.status === RECEIVED || result.status === HELD;
}

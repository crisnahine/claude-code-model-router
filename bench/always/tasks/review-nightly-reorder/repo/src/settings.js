/** What is the same for all bakeries. docs/ordering.md and docs/operations.md say why. */
export const SETTINGS = {
  timeZone: "Europe/Copenhagen",
  purchasingMail: "purchasing@brackenloaf.example",
  /** The road to Weirside is closed when the river is high, so it keeps twice the safety stock. */
  safetyFactor: { weirside: 2 },
};

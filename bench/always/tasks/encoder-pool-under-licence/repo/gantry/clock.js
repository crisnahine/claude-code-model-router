/** The clock of the machine. Everything that has to do with time gets a clock, so that a test can bring its own. */
export const clock = {
  now: () => Date.now(),
  setTimeout: (fn, ms) => setTimeout(fn, ms),
  clearTimeout: (handle) => clearTimeout(handle),
};

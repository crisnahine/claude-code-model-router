/** Something in a plan file is wrong. `line` is the number of the line. */
export class PlanError extends Error {
  constructor(line, message) {
    super(`line ${line}: ${message}`);
    this.name = 'PlanError';
    this.line = line;
  }
}

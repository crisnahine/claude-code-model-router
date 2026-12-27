/** A code that docs/pack-codes.md has no reading for. */
export class UnreadableCode extends Error {
  constructor(message) {
    super(message);
    this.name = "UnreadableCode";
  }
}

/** Something that the user of a command did wrong. */
export class UsageError extends Error {
  constructor(message) {
    super(message);
    this.name = "UsageError";
  }
}

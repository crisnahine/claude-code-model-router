/** The outbox has no room for another reading. */
export class OutboxFull extends Error {
  name = 'OutboxFull';
}

/** The outbox was closed. */
export class OutboxClosed extends Error {
  name = 'OutboxClosed';
}

/** The weather office didn't accept a request. */
export class OfficeError extends Error {
  name = 'OfficeError';

  constructor(message, { retryAfter, final = false } = {}) {
    super(message);
    if (retryAfter !== undefined) this.retryAfter = retryAfter;
    this.final = final;
  }
}

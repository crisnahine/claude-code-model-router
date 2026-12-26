/** An answer that isn't 200. The codes are listed in docs/search-api.md. */
export class HttpError extends Error {
  readonly status: number;
  readonly code: string;
  readonly headers: Record<string, string>;

  constructor(status: number, code: string, message: string, headers: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.headers = headers;
  }
}

export const badRequest = (message: string): HttpError => new HttpError(400, "bad_request", message);
export const badCursor = (): HttpError => new HttpError(400, "bad_cursor", "This cursor was not made by us.");
export const cursorMismatch = (): HttpError =>
  new HttpError(400, "cursor_mismatch", "This cursor belongs to a search with other parameters.");
export const cursorExpired = (): HttpError =>
  new HttpError(410, "cursor_expired", "This cursor is too old. Start again without one.");

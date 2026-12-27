/** The pool has no session for a request. `code` says why, docs/encoder-pool.md has the codes. */
export class EncoderError extends Error {
  constructor(code, message, options) {
    super(message, options);
    this.name = 'EncoderError';
    this.code = code;
  }
}

/** Something is wrong with the settings or the command line. */
export class SettingsError extends Error {
  name = 'SettingsError';
}

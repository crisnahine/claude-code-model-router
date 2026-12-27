/** Something that whoever gave the command has to know. `code` is the exit code. */
export class UplinkError extends Error {
  constructor(message, code = 2) {
    super(message);
    this.name = 'UplinkError';
    this.code = code;
  }
}

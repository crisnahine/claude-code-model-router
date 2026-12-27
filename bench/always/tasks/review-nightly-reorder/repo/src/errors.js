/** Something that the caller did wrong. `status` is that of the HTTP answer. */
export class RequestError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

/** Something that is wrong in the data, such as an item without a supplier. */
export class DataError extends Error {}

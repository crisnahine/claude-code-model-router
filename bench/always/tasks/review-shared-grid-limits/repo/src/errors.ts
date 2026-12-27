/** An order that isn't as docs/orders.md says. */
export class BadOrder extends Error {}

/** A connection that isn't in data/parks.json. */
export class UnknownConnection extends Error {
  constructor(id: string) {
    super(`there is no connection ${id}`);
  }
}

/** A controller that gave no answer, three times (SND-3). */
export class ControllerSilent extends Error {
  readonly park: string;

  constructor(park: string) {
    super(`the controller of ${park} doesn't answer`);
    this.park = park;
  }
}

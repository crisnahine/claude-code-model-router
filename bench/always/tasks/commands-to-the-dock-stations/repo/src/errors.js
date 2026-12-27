// A station didn't answer in time. Whether it has done the command isn't known.
export class DockTimeout extends Error {
  name = 'DockTimeout';
  code = 'DOCK_TIMEOUT';

  constructor(station) {
    super(`station ${station} doesn't answer`);
    this.station = station;
  }
}

// The dispatcher takes nothing any more.
export class DispatcherClosed extends Error {
  name = 'DispatcherClosed';
  code = 'DISPATCHER_CLOSED';

  constructor() {
    super('the dispatcher is closed');
  }
}

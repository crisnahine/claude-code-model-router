// A bike goes out, a bike comes in. The lamp over the dock says how it went.

export async function takeOut(docks, station, dock, { signal } = {}) {
  const [{ bike }] = await Promise.all([
    docks.ask(station, { do: 'release', dock }, { signal }),
    docks.ask(station, { do: 'light', dock, colour: 'green' }),
  ]);
  return bike;
}

export async function bringIn(docks, station, dock) {
  const { bike } = await docks.ask(station, { do: 'secure', dock });
  docks.ask(station, { do: 'light', dock, colour: 'off' }).catch(() => {}); // a lamp is not worth an error
  return bike;
}

// What the map on a customer's phone shows. Many phones ask for the same station at the same time.
export async function freeBikes(docks, station, { signal } = {}) {
  const { docks: held } = await docks.ask(station, { do: 'state' }, { signal });
  return held.filter((bike) => bike !== null).length;
}

// The round at night: what does each station hold? One that doesn't answer is left for the morning.
export async function nightRound(docks, stations, { signal } = {}) {
  const found = await Promise.allSettled(stations.map((station) => docks.ask(station, { do: 'state' }, { signal })));
  signal?.throwIfAborted();
  const bikes = new Map();
  const silent = [];
  found.forEach((one, i) => {
    if (one.status === 'rejected') silent.push(stations[i]);
    else for (const bike of one.value.docks) if (bike !== null) bikes.set(bike, stations[i]);
  });
  return { bikes, silent };
}

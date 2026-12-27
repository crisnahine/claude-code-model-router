// The way to the stations: the gateway takes a command over HTTP and answers when the station has.
export function createLink(gateway, { fetch = globalThis.fetch } = {}) {
  return {
    async send(station, command, { signal } = {}) {
      const response = await fetch(new URL(`/stations/${station}`, gateway), {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(command),
        signal,
      });
      if (response.status === 409) throw Object.assign(new Error(`station ${station} is busy`), { code: 'BUSY' });
      if (!response.ok) throw Object.assign(new Error(`station ${station}: ${response.status}`), { code: 'STATION' });
      return response.json();
    },
  };
}

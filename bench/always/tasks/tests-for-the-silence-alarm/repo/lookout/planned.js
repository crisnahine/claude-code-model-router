/** Reads data/planned.json: `[{ "from": "2026-11-29T10:00:00Z", "to": "2026-11-29T10:01:00Z", "why": "..." }]`. */
export function readPlanned(list) {
  return list.map(({ from, to, why }) => {
    const planned = { from: Date.parse(from), to: Date.parse(to) };
    if (!(planned.from < planned.to)) throw new RangeError(`a planned silence (${why}) has no length`);
    return planned;
  });
}

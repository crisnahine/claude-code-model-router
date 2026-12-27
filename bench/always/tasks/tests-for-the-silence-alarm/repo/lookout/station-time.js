/** The station is an hour ahead of UTC in winter and two in summer, by the rule of the European Union. */

const HOUR = 3_600_000;

function lastSundayAtOne(year, month) {
  const last = new Date(Date.UTC(year, month + 1, 0, 1));
  return last.getTime() - last.getUTCDay() * 24 * HOUR;
}

/** `{ date: '2026-12-07', day: 1, time: '11:00:05' }` at the station, with 0 for Sunday. */
export function stationTime(at) {
  const year = new Date(at).getUTCFullYear();
  const summer = at >= lastSundayAtOne(year, 2) && at < lastSundayAtOne(year, 9);
  const local = new Date(at + (summer ? 2 : 1) * HOUR);
  const text = local.toISOString();
  return { date: text.slice(0, 10), day: local.getUTCDay(), time: text.slice(11, 19) };
}

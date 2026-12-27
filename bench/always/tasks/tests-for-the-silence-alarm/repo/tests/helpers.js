/** Turns `10:00:05` on 7 December 2026, in the station's time, into milliseconds. */
export function on7December(time) {
  return Date.parse(`2026-12-07T${time}+01:00`);
}

/** The names that the tests give to phones. */
export const duty = {
  head: 'head',
  week: Object.fromEntries([0, 1, 2, 3, 4, 5, 6].map((day) => [day, { day: `day-${day}`, night: `night-${day}` }])),
  exceptions: { '2026-12-24': { day: 'eve', night: 'eve' } },
};

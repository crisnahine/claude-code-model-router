/** Days and times of a week. A moment is the number of minutes since Monday, 00:00. */

export const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
export const DAY = 24 * 60;
export const WEEK = 7 * DAY;

/** `mon,thu-sat` as the numbers of the days, or null if that is no list of days. */
export function readDays(text) {
  if (text === 'daily') return DAYS.map((_, n) => n);
  const found = new Set();
  for (const part of text.split(',')) {
    const [first, last = first, ...rest] = part.split('-').map((day) => DAYS.indexOf(day));
    if (first < 0 || last < 0 || rest.length) return null;
    for (let day = first; ; day = (day + 1) % 7) {
      found.add(day);
      if (day === last) break;
    }
  }
  return [...found].sort((a, b) => a - b);
}

/** `23:30` in minutes, or null. */
export function readTime(text) {
  const found = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(text);
  return found && Number(found[1]) * 60 + Number(found[2]);
}

export function writeTime(minutes) {
  const time = minutes % DAY;
  return `${String(Math.floor(time / 60)).padStart(2, '0')}:${String(time % 60).padStart(2, '0')}`;
}

/** Whether two spans of minutes overlap in a week that begins again and again. */
export function overlap(one, other) {
  return [-WEEK, 0, WEEK].some((shift) => one.from < other.to + shift && other.from + shift < one.to);
}

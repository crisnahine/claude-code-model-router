export const MINUTE = 60_000;
export const HOUR = 60 * MINUTE;
export const DAY = 24 * HOUR;

// The end of a hire without an end: the club and the camp site bring a bike back when they are done with it.
export const OPEN_END = Infinity;

// `due` of an event is a text or null, the end of a hire is a Date or OPEN_END.
export function endOf(due) {
  return due === null ? OPEN_END : new Date(due);
}

export function dueText(end) {
  return end instanceof Date ? end.toISOString() : null;
}

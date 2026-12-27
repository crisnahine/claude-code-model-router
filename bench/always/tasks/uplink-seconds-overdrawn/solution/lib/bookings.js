import { UplinkError } from './errors.js';

// What the bookings are, without any files. Each of the first three functions looks at the bookings as they are and returns
// `{ entry, answer }`. `entry` is what has to be written down, and is missing when nothing changes.

/** Seconds that a booking takes of its day. */
function counts({ state, seconds, sent }) {
  return state === 'cancelled' ? 0 : state === 'sent' ? sent : seconds;
}

function sumOf(bookings, day) {
  return bookings.reduce((sum, booking) => (booking.day === day ? sum + counts(booking) : sum), 0);
}

function find(bookings, number) {
  const booking = bookings[number - 1];
  if (!booking) throw new UplinkError(`there is no booking ${number}`);
  return booking;
}

function refuse({ number, state, sent }) {
  throw new UplinkError(state === 'sent' ? `${number} is sent, ${sent} s` : `${number} is cancelled`, 4);
}

export function ask(bookings, { mission, day, seconds, ref }, limit) {
  const before = ref === undefined ? undefined : bookings.find((booking) => booking.ref === ref);
  if (before) return { answer: before.number };
  const left = limit - sumOf(bookings, day);
  if (seconds > left) throw new UplinkError(`no room, ${left} s are left on ${day}`, 3);
  return { entry: { what: 'ask', mission, day, seconds, ref }, answer: bookings.length + 1 };
}

export function sent(bookings, number, seconds) {
  const booking = find(bookings, number);
  if (seconds > booking.seconds) throw new UplinkError(`only ${booking.seconds} s are booked for ${number}`);
  if (booking.state === 'sent' && booking.sent === seconds) return {};
  if (booking.state !== 'asked') refuse(booking);
  return { entry: { what: 'sent', booking: number, seconds } };
}

export function cancel(bookings, number) {
  const booking = find(bookings, number);
  if (booking.state === 'cancelled') return {};
  if (booking.state !== 'asked') refuse(booking);
  return { entry: { what: 'cancel', booking: number } };
}

/** The bookings after one more entry. A booking knows the ids of the entries that made it what it is. */
export function after(bookings, { what, booking, seconds, id, ...rest }) {
  if (what === 'ask') return [...bookings, { number: bookings.length + 1, ...rest, seconds, state: 'asked', ids: [id] }];
  const change = what === 'sent' ? { state: 'sent', sent: seconds } : { state: 'cancelled' };
  return bookings.map((one) => (one.number === booking ? { ...one, ...change, ids: [...(one.ids ?? []), id] } : one));
}

export function dayOf(bookings, day) {
  const found = bookings.filter((booking) => booking.day === day && booking.state !== 'cancelled');
  return { bookings: found.map((booking) => ({ ...booking, seconds: counts(booking) })), sum: sumOf(bookings, day) };
}

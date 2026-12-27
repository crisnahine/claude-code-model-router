// All money is in cents.
import { DAY, HOUR } from './time.js';

// The rate per day for each day begun until the bike is back, and the late rate for each hour begun after the end.
// The hours that are late don't make another day.
export function feeFor(item, hire, at) {
  const late = Math.max(0, at - hire.due);
  const days = Math.max(1, Math.ceil((at - late - hire.from) / DAY));
  return days * item.rate.day + Math.ceil(late / HOUR) * item.rate.late;
}

export function euros(cents) {
  const sign = cents < 0 ? '-' : '';
  return `${sign}${Math.floor(Math.abs(cents) / 100)}.${String(Math.abs(cents) % 100).padStart(2, '0')}`;
}

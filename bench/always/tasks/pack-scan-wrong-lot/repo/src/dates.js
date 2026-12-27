const two = (n) => String(n).padStart(2, "0");

export function daysIn(year, month) {
  return new Date(Date.UTC(year, month, 0)).getUTCDate();
}

/** `YYMMDD` as `YYYY-MM-DD`, or null when there is no such day. */
export function dayFrom(text) {
  const year = 2000 + Number(text.slice(0, 2));
  const month = Number(text.slice(2, 4));
  const day = Number(text.slice(4, 6));
  if (month < 1 || month > 12 || day < 1 || day > daysIn(year, month)) return null;
  return `${year}-${two(month)}-${two(day)}`;
}

/** The same for a use-by date, where the day 00 is the last of the month. */
export function useByFrom(text) {
  if (!text.endsWith("00")) return dayFrom(text);
  const year = 2000 + Number(text.slice(0, 2));
  const month = Number(text.slice(2, 4));
  return month < 1 || month > 12 ? null : `${year}-${two(month)}-${two(daysIn(year, month))}`;
}

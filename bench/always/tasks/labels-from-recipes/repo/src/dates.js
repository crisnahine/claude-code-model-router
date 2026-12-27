/** Dates are texts such as "2026-12-14" everywhere, so they compare with < and >. */
export function isDate(text) {
  if (!/^\d{4}-\d\d-\d\d$/.test(text)) return false;
  const day = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(day.getTime()) && day.toISOString().startsWith(text);
}

/** The one of `versions` that holds on a date: the last whose `from` isn't after it. Undefined before the first. */
export function inForce(versions, date) {
  let found;
  for (const version of versions) {
    if (version.from <= date && (found === undefined || version.from > found.from)) found = version;
  }
  return found;
}

import { SETTINGS } from "./settings.js";

// Swedish writes dates as 2026-12-14, which is the form that we use for days everywhere.
const DAY = new Intl.DateTimeFormat("sv-SE", { timeZone: SETTINGS.timeZone, dateStyle: "short" });

/** The calendar day at the bakeries at an instant, as "2026-12-14". Days compare with < and >. */
export function localDay(instant) {
  return DAY.format(instant);
}

export function isDay(text) {
  return typeof text === "string" && /^\d{4}-\d\d-\d\d$/.test(text) && addDays(text, 0) === text;
}

/** The day `count` days after another. Date.UTC carries over the end of a month or a year by itself. */
export function addDays(day, count) {
  const [year, month, date] = day.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, date + count)).toISOString().slice(0, 10);
}

/** 1 for Monday to 7 for Sunday. */
export function weekday(day) {
  return new Date(`${day}T00:00:00Z`).getUTCDay() || 7;
}

import { Refused } from "./errors.js";

// Days and times are texts (docs/data.md), which sort as they are. For arithmetic they count as UTC, where every day has 24 hours.
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const TIME = /^\d{4}-\d{2}-\d{2}T([01]\d|2[0-3]):[0-5]\d$/;

const textOf = (ms) => new Date(ms).toISOString().slice(0, 16);

export function isDay(text) {
  if (!DAY.test(text)) return false;
  const ms = Date.parse(`${text}T00:00Z`);
  return !Number.isNaN(ms) && textOf(ms).startsWith(text);
}

export function isTime(text) {
  return TIME.test(text) && isDay(text.slice(0, 10));
}

export function checkDay(text) {
  if (!isDay(text)) throw new Refused("bad-day", `${text} is no day`);
  return text;
}

export function dayOf(time) {
  return time.slice(0, 10);
}

export function addDays(day, days) {
  return textOf(Date.parse(`${day}T00:00Z`) + days * 86400000).slice(0, 10);
}

export function addHours(time, hours) {
  return textOf(Date.parse(`${time}Z`) + hours * 3600000);
}

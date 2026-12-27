import { Usage } from './errors.js';

const DAY = 86_400_000;

/** A day is text such as 2026-12-07 everywhere in Strongroom, so days compare as text. */
export function readDay(text) {
  const ms = /^\d{4}-\d{2}-\d{2}$/.test(text) ? Date.parse(`${text}T00:00:00Z`) : NaN;
  if (Number.isNaN(ms) || new Date(ms).toISOString().slice(0, 10) !== text) throw new Usage(`${text} is no day`);
  return text;
}

export function daysBetween(from, to) {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY);
}

/** Only the command line asks for this, and only without --today. */
export function thisDay() {
  return new Date().toISOString().slice(0, 10);
}

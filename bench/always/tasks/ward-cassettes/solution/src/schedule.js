import { addDays, addHours, dayOf } from "./times.js";

const WEEKDAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const weekday = (day) => WEEKDAYS[new Date(`${day}T00:00Z`).getUTCDay()];
const daysBetween = (first, second) => Math.round((Date.parse(second) - Date.parse(first)) / 86400000);

/** The times that the schedule makes from `from` up to `to`, before start, stop and pauses. */
function* times({ schedule, start }, from, to) {
  if (schedule.kind === "as-needed") return;
  if (schedule.kind === "interval") {
    for (let time = start; time < to; time = addHours(time, schedule.hours)) yield time;
    return;
  }
  for (let day = dayOf(from); day <= dayOf(to); day = addDays(day, 1)) {
    if (schedule.kind === "every-days" && daysBetween(dayOf(start), day) % schedule.days !== 0) continue;
    if (schedule.kind === "weekdays" && !schedule.weekdays.includes(weekday(day))) continue;
    for (const time of schedule.times) yield `${day}T${time}`;
  }
}

/** The amount on a day, or null when the last step is over. */
function amountOn({ dose, steps, start }, day) {
  if (!steps) return dose;
  let left = daysBetween(dayOf(start), day);
  for (const step of steps) {
    if (left < step.days) return step.dose;
    left -= step.days;
  }
  return null;
}

/** Whether a time falls into one of the entries with `from` and `to`. */
export function within(entries, time) {
  return entries.some(({ from, to }) => from <= time && (to === null || time < to));
}

/** The doses of a prescription that are due from `from` up to `to` (docs/prescriptions.md), also those in a pause. */
export function dosesDue(prescription, from, to) {
  const { start, stop } = prescription;
  return [...new Set(times(prescription, from, to))]
    .filter((due) => due >= from && due < to && due >= start && (stop === null || due < stop))
    .map((due) => ({ due, dose: amountOn(prescription, dayOf(due)) }))
    .filter(({ dose }) => dose !== null);
}

import { readJson } from "./store.js";

export function loadPrescriptions(folder) {
  return readJson(folder, "prescriptions.json");
}

function when({ schedule, start }) {
  const times = schedule.times?.join(", ");
  switch (schedule.kind) {
    case "daily":
      return `every day at ${times}`;
    case "every-days":
      return `every ${schedule.days} days at ${times}`;
    case "weekdays":
      return `${schedule.weekdays.join(", ")} at ${times}`;
    case "interval":
      return `every ${schedule.hours} hours from ${start}`;
    case "as-needed":
      return "as needed";
    default:
      throw new Error(`no schedule ${schedule.kind}`);
  }
}

function howMuch({ dose, steps }) {
  return steps ? steps.map((step) => `${step.dose} mg for ${step.days} days`).join(", then ") : `${dose} mg`;
}

/** One line for a person who reads the list of a ward. */
export function describe(prescription) {
  const { id, substance, form, critical } = prescription;
  return `${id}: ${substance}, ${form}, ${howMuch(prescription)}, ${when(prescription)}${critical ? ", critical" : ""}`;
}

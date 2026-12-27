import { Refused } from "./errors.js";
import { readJson } from "./store.js";

export function findWard(folder, id) {
  const ward = readJson(folder, "wards.json").find((each) => each.id === id);
  if (!ward) throw new Refused("unknown-ward", `there is no ward ${id}`);
  return ward;
}

export function patientsOn(folder, ward) {
  return readJson(folder, "patients.json").filter((patient) => patient.ward === ward.id);
}

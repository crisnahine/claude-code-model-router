import { isOn } from "../flags/client";

export interface VehicleInput {
  kind: string;
  lengthM: string;
  heightM: string;
  plate: string;
}

const PLATE = /^[A-Z0-9 -]{2,12}$/;

/** What is wrong with the form, by field. An empty object means that it can be sent. */
export function validate(input: VehicleInput): Partial<Record<keyof VehicleInput, string>> {
  const errors: Partial<Record<keyof VehicleInput, string>> = {};
  const length = Number(input.lengthM.replace(",", "."));
  if (input.lengthM && !(length >= 1 && length <= 20)) {
    errors.lengthM = "Between 1 and 20 metres, please";
  }
  if (asksHeight(input.kind)) {
    const height = Number(input.heightM.replace(",", "."));
    if (!(height > 0.5 && height < 4.8)) errors.heightM = "We need the height, with anything on the roof";
  }
  if (input.plate && !PLATE.test(input.plate.toUpperCase())) {
    errors.plate = "Letters, digits, spaces and dashes only";
  }
  return errors;
}

/** Vans and campers may be too high for the closed deck, so we ask. */
export function asksHeight(kind: string): boolean {
  if (kind !== "van" && kind !== "camper") return false;
  return isOn("booking.vehicle-height-check", { fallback: false });
}

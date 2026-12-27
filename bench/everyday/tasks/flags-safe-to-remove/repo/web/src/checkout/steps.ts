import { isOn } from "../flags/client";
import { Flag } from "../flags/keys";

export type StepId = "passengers" | "vehicle" | "extras" | "payment";

export interface Cart {
  passengers: number;
  hasVehicle: boolean;
  nightSailing: boolean;
  freeCabins: number;
  totalPence: number;
}

/** The pages of the checkout, each with the forms on it. */
export function pages(cart: Cart): StepId[][] {
  const steps: StepId[] = ["passengers"];
  if (cart.hasVehicle) steps.push("vehicle");
  steps.push("extras", "payment");
  if (isOn(Flag.onePageCheckout, { fallback: true })) return [steps];
  return steps.map((step) => [step]);
}

/** Whether the last step offers a cabin. */
export function offersCabin(cart: Cart): boolean {
  if (!cart.nightSailing || cart.freeCabins === 0) return false;
  return isOn("web.upsell-cabins", { fallback: false });
}

export function progress(all: StepId[][], current: number): string {
  if (all.length === 1) return "";
  return `Step ${current + 1} of ${all.length}`;
}

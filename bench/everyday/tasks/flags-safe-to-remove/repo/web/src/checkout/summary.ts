import { isOn } from "../flags/client";
import { Flag } from "../flags/keys";
import type { Cart } from "./steps";

const money = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });

export interface SummaryBox {
  className: string;
  lines: string[];
  badges: string[];
}

/** The box with the total beside the forms. */
export function summaryBox(cart: Cart): SummaryBox {
  const sticky = isOn(Flag.stickySummary);
  const people = cart.passengers === 1 ? "1 passenger" : `${cart.passengers} passengers`;
  return {
    className: sticky ? "summary summary--sticky" : "summary",
    lines: [people, cart.hasVehicle ? "1 vehicle" : "No vehicle", `Total ${money.format(cart.totalPence / 100)}`],
    badges: badges(),
  };
}

function badges(): string[] {
  if (!isOn("web.trust-badges", { fallback: false })) return [];
  return ["/img/schemes.svg", "/img/ferry-association.svg"];
}

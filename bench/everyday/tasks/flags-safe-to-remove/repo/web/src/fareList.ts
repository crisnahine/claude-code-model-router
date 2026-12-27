import { isOn } from "./flags/client";
import { Flag } from "./flags/keys";

export interface Offer {
  sailingId: string;
  departs: string;
  family: "saver" | "standard" | "flexible";
  totalPence: number;
}

export interface Row {
  offer: Offer;
  strikePence?: number;
}

/** Whether the visitor picks Saver, Standard or Flexible before the sailing. */
export function picksFamilyFirst(offers: Offer[]): boolean {
  const families = new Set(offers.map((offer) => offer.family));
  return families.size > 1 && isOn(Flag.familyPicker, { fallback: false });
}

/** The saver fares, with the flexible fare of the same sailing struck through beside them. */
export function saverRows(offers: Offer[]): Row[] {
  const anchor = isOn("web.price-anchoring", { fallback: true });
  const flexible = new Map(offers.filter((o) => o.family === "flexible").map((o) => [o.sailingId, o.totalPence]));
  return offers
    .filter((offer) => offer.family === "saver")
    .sort((a, b) => a.departs.localeCompare(b.departs))
    .map((offer) => (anchor ? { offer, strikePence: flexible.get(offer.sailingId) } : { offer }));
}

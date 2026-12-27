import { isOn } from "./flags/client";
import { Flag } from "./flags/keys";

export interface Seat {
  id: string;
  free: boolean;
  step_free: boolean;
}

export interface DeckMap {
  name: string;
  rows: number;
  across: number;
  seats: Seat[];
}

const SEAT_PX = 28;
const AISLE_PX = 22;

/** Whether to draw the map or the drop-down with counts. A screen under 320 pixels gets the drop-down. */
export function showsMap(widthPx: number): boolean {
  return isOn(Flag.seatMap, { fallback: true }) && widthPx >= 320;
}

/** Where the seat goes: the aisle is in the middle of the row. */
export function position(seat: Seat, across: number): { x: number; y: number } {
  const row = parseInt(seat.id, 10);
  const column = "ABCDEFGHJK".indexOf(seat.id.slice(-1));
  const aisle = column >= Math.ceil(across / 2) ? AISLE_PX : 0;
  return { x: column * SEAT_PX + aisle, y: (row - 1) * SEAT_PX };
}

export function label(seat: Seat): string {
  const parts = [`Seat ${seat.id}`, seat.free ? "free" : "taken"];
  if (seat.step_free) parts.push("step-free access");
  return parts.join(", ");
}

/** The arrow keys go from seat to seat and skip those that are taken. */
export function nextFree(deck: DeckMap, from: string, step: 1 | -1): string {
  const at = deck.seats.findIndex((seat) => seat.id === from);
  for (let i = at + step; i >= 0 && i < deck.seats.length; i += step) {
    if (deck.seats[i].free) return deck.seats[i].id;
  }
  return from;
}

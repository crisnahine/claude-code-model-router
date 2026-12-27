import type { Park } from "./types.ts";

/**
 * Shares out what a connection may deliver among its parks, as docs/sharing.md says. Returns the set point of each park in
 * whole kilowatts, by its id.
 */
export function share(parks: Park[], allowedKw: number): Map<string, number> {
  const setPoints = new Map(parks.map((park) => [park.id, 0]));
  const ranks = [...new Set(parks.map((park) => park.rank))].sort();
  let left = Math.round(allowedKw * 100); // in hundredths of a kilowatt: whole numbers, so nothing is lost before the rounding
  for (const rank of ranks) {
    const served = parks.filter((park) => park.rank === rank && park.inService);
    const wanted = 100 * served.reduce((sum, park) => sum + park.acKw, 0);
    for (const park of served) {
      setPoints.set(park.id, left >= wanted ? park.acKw : Math.floor((park.acKw * left) / wanted));
    }
    left = Math.max(0, left - wanted);
  }
  return setPoints;
}

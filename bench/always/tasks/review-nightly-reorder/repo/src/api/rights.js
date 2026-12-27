import { RequestError } from "../errors.js";

/** Refuses everybody who isn't in purchasing. */
export function requirePurchasing(user) {
  if (user?.role !== "purchasing") throw new RequestError(403, "only purchasing may do that");
}

/** Refuses head bakers of other bakeries. Purchasing may work on the orders of all. */
export function requireBakery(user, bakery) {
  if (user?.role === "purchasing") return;
  if (user?.role !== "head-baker" || user.bakery !== bakery) throw new RequestError(403, `not your bakery: ${bakery}`);
}

/**
 * What a shop may show. The back office changes this at any minute, so it is asked anew for each answer and is not part
 * of the catalog (docs/cursors.md, "Short pages").
 */
import { readFileSync } from "node:fs";

export interface Agreements {
  /** Brands that a shop has no agreement for. */
  closedBrands: Record<string, string[]>;
  /** Products that nobody may show before a moment. */
  embargoes: Record<string, string>;
}

export class Visibility {
  readonly #read: () => Agreements;

  constructor(read: () => Agreements) {
    this.#read = read;
  }

  /** A test for the products of one answer. */
  forShop(shop: string, now: Date): (product: { id: string; brand: string }) => boolean {
    const { closedBrands, embargoes } = this.#read();
    const closed = new Set(closedBrands[shop] ?? []);
    return ({ id, brand }) => !closed.has(brand) && !(id in embargoes && now < new Date(embargoes[id]!));
  }
}

export const agreementsFile = new URL("../../../data/agreements.json", import.meta.url);

export function agreementsFromFile(file: URL = agreementsFile): () => Agreements {
  return () => JSON.parse(readFileSync(file, "utf8"));
}

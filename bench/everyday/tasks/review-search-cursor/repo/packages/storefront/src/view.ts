/** Draws the search page as HTML. */
import type { Facets, Product } from "../../client/src/index.ts";
import { toAddress } from "./address.ts";
import type { SearchState } from "./searchState.ts";

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function escape(text: string): string {
  return text.replace(/[&<>"']/g, (sign) => ENTITIES[sign]!);
}

export function price(cents: number | null): string {
  if (cents === null) return "Price on request";
  const [euros, rest] = (cents / 100).toFixed(2).split(".");
  return `€ ${euros!.replace(/\B(?=(\d{3})+$)/g, ".")},${rest}`;
}

function card(product: Product): string {
  const stock = product.in_stock ? "In stock" : "Not in stock";
  return `<li><a href="/p/${escape(product.id)}">${escape(product.name)}</a> <span>${escape(product.brand)}</span> `
    + `<b>${price(product.price_cents)}</b> <i>${stock}</i></li>`;
}

export function results(state: SearchState): string {
  const list = `<ul class="products">${state.items.map(card).join("")}</ul>`;
  if (state.status === "failed") {
    return `${list}<p class="error">The search didn't work. <button data-do="try-again">Try again</button></p>`;
  }
  if (state.status === "loading") return `${list}<p class="busy">Searching…</p>`;
  if (state.items.length === 0) return `<p class="none">We found nothing. Try fewer words or filters.</p>`;
  return state.next === null ? list : `${list}<button data-do="show-more">Show more</button>`;
}

/** The categories and brands to choose from, each a link to the search with that filter. */
export function choices(state: SearchState, facets: Facets): string {
  const group = (title: string, field: "category" | "brand", counts: Record<string, number>): string => {
    const links = Object.entries(counts).map(([name, count]) => {
      const chosen = state.filters[field] === name;
      const filters = { ...state.filters, [field]: chosen ? undefined : name };
      return `<li${chosen ? ' class="chosen"' : ""}><a href="${escape(toAddress(filters, state.sort))}">`
        + `${escape(name)} (${count})</a></li>`;
    });
    return `<h3>${title}</h3><ul>${links.join("")}</ul>`;
  };
  return group("Category", "category", facets.categories) + group("Brand", "brand", facets.brands);
}

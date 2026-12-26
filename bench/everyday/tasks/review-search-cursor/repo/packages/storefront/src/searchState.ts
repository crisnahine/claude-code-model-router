/**
 * What the search page knows, and how it changes. No network and no HTML here: controller.ts fetches what the state asks
 * for, and view.ts draws it.
 */
import type { Filters, Product, SearchPage, SearchParams, Sort } from "../../client/src/index.ts";

export interface SearchState {
  filters: Filters;
  sort: Sort;
  items: Product[];
  /** Where "Show more" goes on. Null at the start of a search, and when there is no more. */
  next: string | null;
  status: "loading" | "ready" | "failed";
  /** The number of the last request. An answer to an earlier one is thrown away. */
  request: number;
}

export type Action =
  | { type: "wordsChanged"; q: string }
  | { type: "filterChanged"; filters: Omit<Filters, "q"> }
  | { type: "sortChanged"; sort: Sort }
  | { type: "opened"; filters: Filters; sort: Sort }
  | { type: "moreWanted" }
  | { type: "triedAgain" }
  | { type: "pageCame"; request: number; page: SearchPage }
  | { type: "cursorExpired"; request: number }
  | { type: "failed"; request: number };

export const PAGE_SIZE = 24;

export function emptySearch(): SearchState {
  return { filters: {}, sort: "relevance", items: [], next: null, status: "loading", request: 1 };
}

/** The same search from the top. */
function fromTheTop(state: SearchState): SearchState {
  return { ...state, items: [], next: null, status: "loading", request: state.request + 1 };
}

export function reduce(state: SearchState, action: Action): SearchState {
  switch (action.type) {
    case "wordsChanged":
      return { ...fromTheTop(state), filters: { ...state.filters, q: action.q } };
    case "filterChanged":
      return {
        ...state,
        filters: { ...action.filters, q: state.filters.q },
        items: [],
        status: "loading",
        request: state.request + 1,
      };
    case "sortChanged":
      return { ...fromTheTop(state), sort: action.sort };
    case "opened":
      return { ...fromTheTop(state), filters: action.filters, sort: action.sort };
    case "moreWanted":
      if (state.status !== "ready" || state.next === null) return state;
      return { ...state, status: "loading", request: state.request + 1 };
    case "triedAgain":
      if (state.status !== "failed") return state;
      return { ...state, status: "loading", request: state.request + 1 };
    case "pageCame": {
      if (action.request !== state.request) return state;
      const { items, next } = action.page;
      if (items.length === 0 && next !== null) {
        // Nothing of this page may be shown here, so the next one is fetched at once.
        return { ...state, next, request: state.request + 1 };
      }
      return { ...state, items: [...state.items, ...items], next, status: "ready" };
    }
    case "cursorExpired":
      return action.request === state.request ? fromTheTop(state) : state;
    case "failed":
      return action.request === state.request ? { ...state, status: "failed" } : state;
  }
}

/** What to ask the API for while the status is "loading". */
export function wantedPage(state: SearchState): SearchParams {
  return { ...state.filters, sort: state.sort, limit: PAGE_SIZE, cursor: state.next };
}

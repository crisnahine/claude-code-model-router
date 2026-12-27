/** Fetches what the state asks for, and tells whoever draws the page about each change. */
import { ApiError, type CatalogClient } from "../../client/src/index.ts";
import { type Action, emptySearch, reduce, type SearchState, wantedPage } from "./searchState.ts";

export class SearchController {
  #state: SearchState = emptySearch();
  readonly #client: Pick<CatalogClient, "search">;
  readonly #changed: (state: SearchState) => void;

  constructor(client: Pick<CatalogClient, "search">, changed: (state: SearchState) => void) {
    this.#client = client;
    this.#changed = changed;
  }

  get state(): SearchState {
    return this.#state;
  }

  /** Does what the visitor asked for. The promise is done when the page has settled. */
  async dispatch(action: Action): Promise<void> {
    const before = this.#state;
    this.#state = reduce(before, action);
    if (this.#state === before) return;
    this.#changed(this.#state);
    if (this.#state.status === "loading" && this.#state.request !== before.request) await this.#fetch(this.#state);
  }

  async #fetch(state: SearchState): Promise<void> {
    const { request } = state;
    let answer: Action;
    try {
      answer = { type: "pageCame", request, page: await this.#client.search(wantedPage(state)) };
    } catch (error) {
      const expired = error instanceof ApiError && error.code === "cursor_expired";
      answer = { type: expired ? "cursorExpired" : "failed", request };
    }
    await this.dispatch(answer);
  }
}

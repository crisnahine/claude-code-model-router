/** Keeps the answers of the last seconds in memory (docs/operations.md, "The cache"). */
import type { SearchQuery } from "./query.ts";

const MOST_ANSWERS = 5000;

export function cacheKey(query: SearchQuery): string {
  const { shop, q, category, brand, minPrice, maxPrice, inStock, addedSince, sort, page, limit } = query;
  return JSON.stringify([shop, q, category, brand, minPrice, maxPrice, inStock, addedSince, sort, page, limit]);
}

export class AnswerCache<T> {
  readonly #keepMs: number;
  readonly #answers = new Map<string, { answer: T; until: number }>();

  constructor(seconds: number) {
    this.#keepMs = seconds * 1000;
  }

  get(key: string, now: Date): T | undefined {
    const kept = this.#answers.get(key);
    if (kept === undefined) return undefined;
    if (kept.until > now.getTime()) return kept.answer;
    this.#answers.delete(key);
    return undefined;
  }

  put(key: string, answer: T, now: Date): void {
    if (this.#keepMs === 0) return;
    if (this.#answers.size >= MOST_ANSWERS) {
      // A Map keeps the order in which its keys were added, so this is the oldest one.
      this.#answers.delete(this.#answers.keys().next().value!);
    }
    this.#answers.set(key, { answer, until: now.getTime() + this.#keepMs });
  }
}

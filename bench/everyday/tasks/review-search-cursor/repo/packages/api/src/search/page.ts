/** Makes the answer to a search. */
import type { DatabaseSync } from "node:sqlite";
import type { ProductRow } from "../catalog.ts";
import type { Visibility } from "../visibility.ts";
import { readCursor, writeCursor } from "./cursor.ts";
import type { SearchQuery, Sort } from "./query.ts";
import { countAll, ORDERS, pageAfter, pageByNumber, type Position } from "./sql.ts";

export interface Item {
  id: string;
  name: string;
  brand: string;
  category: string;
  price_cents: number | null;
  in_stock: boolean;
  added_on: string;
}

export interface CursorPage {
  items: Item[];
  next: string | null;
}

export interface NumberedPage {
  items: Item[];
  total: number;
  page: number;
  pages: number;
}

type FoundRow = ProductRow & { score: number };

export function toItem(row: ProductRow): Item {
  return {
    id: row.id,
    name: row.name,
    brand: row.brand,
    category: row.category,
    price_cents: row.price_cents,
    in_stock: row.stock > 0,
    added_on: row.added_on,
  };
}

function positionOf(row: FoundRow, sort: Sort): Position {
  return { value: row[ORDERS[sort].column] ?? 0, id: row.id };
}

export interface Tools {
  db: DatabaseSync;
  visibility: Visibility;
  cursorSecret: string;
}

export function searchByCursor(tools: Tools, query: SearchQuery, now: Date): CursorPage {
  const after = query.cursor === null ? null : readCursor(query.cursor, query, tools.cursorSecret, now);
  // One more than the page holds, to see whether there is more.
  const [sql, values] = pageAfter(query, query.sort, after, query.limit + 1);
  const rows = tools.db.prepare(sql).all(values) as unknown as FoundRow[];
  const read = rows.slice(0, query.limit);
  const last = read.at(-1);
  return {
    items: read.filter(tools.visibility.forShop(query.shop, now)).map(toItem),
    next: rows.length > query.limit && last
      ? writeCursor(query, positionOf(last, query.sort), tools.cursorSecret, now)
      : null,
  };
}

/** The old way (docs/search-api.md). The total counts all matches, also those that the shop may not show. */
export function searchByNumber(tools: Tools, query: SearchQuery, page: number, now: Date): NumberedPage {
  const [countSql, countValues] = countAll(query);
  const { n: total } = tools.db.prepare(countSql).get(countValues) as { n: number };
  const [sql, values] = pageByNumber(query, query.sort, page, query.limit);
  const rows = tools.db.prepare(sql).all(values) as unknown as FoundRow[];
  return {
    items: rows.filter(tools.visibility.forShop(query.shop, now)).map(toItem),
    total,
    page,
    pages: Math.max(1, Math.ceil(total / query.limit)),
  };
}

/** The queries on the catalog. Every value goes in as a parameter. */
import type { Filters, Sort } from "./query.ts";

export type Values = Record<string, string | number>;

/** Where a page ended: the sort value and the id of its last product. */
export interface Position {
  value: string | number | null;
  id: string;
}

interface Order {
  column: "score" | "price_cents" | "sort_name" | "added_on";
  descending: boolean;
}

export const ORDERS: Record<Sort, Order> = {
  relevance: { column: "score", descending: true },
  price: { column: "price_cents", descending: false },
  "-price": { column: "price_cents", descending: true },
  name: { column: "sort_name", descending: false },
  newest: { column: "added_on", descending: true },
};

/** The products that match, each with its score, as a query to select from. */
function matches(filters: Filters, values: Values): string {
  const where: string[] = [];
  const score: string[] = ["0"];
  const terms = filters.q === "" ? [] : filters.q.split(" ");
  terms.forEach((term, n) => {
    values[`term${n}`] = term;
    const inName = `instr(sort_name, :term${n}) > 0`;
    const inBrand = `instr(sort_brand, :term${n}) > 0`;
    const inTags = `instr(tags, :term${n}) > 0`;
    where.push(`(${inName} OR ${inBrand} OR ${inTags})`);
    score.push(`(CASE WHEN ${inName} THEN 5 ELSE 0 END)`, `(CASE WHEN ${inBrand} THEN 3 ELSE 0 END)`,
      `(CASE WHEN ${inTags} THEN 1 ELSE 0 END)`);
  });
  const equal = (column: string, value: string | null): void => {
    if (value === null) return;
    values[column] = value;
    where.push(`${column} = :${column}`);
  };
  equal("category", filters.category);
  equal("brand", filters.brand);
  if (filters.minPrice !== null) {
    values.min_price = filters.minPrice;
    where.push("price_cents >= :min_price");
  }
  if (filters.maxPrice !== null) {
    values.max_price = filters.maxPrice;
    where.push("price_cents <= :max_price");
  }
  if (filters.inStock) where.push("stock > 0");
  if (filters.addedSince !== null) {
    values.added_since = filters.addedSince;
    where.push("added_on >= :added_since");
  }
  return `SELECT *, ${score.join(" + ")} AS score FROM products WHERE ${where.join(" AND ") || "1"}`;
}

function orderBy({ column, descending }: Order): string {
  return `${column} ${descending ? "DESC" : "ASC"} NULLS LAST, id ASC`;
}

/** What comes after a position. Products without a value are at the end, so they come after every one that has a value. */
function beyond({ column, descending }: Order, position: Position, values: Values): string {
  values.after_id = position.id;
  if (position.value === null) return `${column} IS NULL AND id > :after_id`;
  values.after_value = position.value;
  const further = descending ? "<" : ">";
  return `${column} ${further} :after_value
      OR (${column} = :after_value AND id ${further} :after_id)
      OR ${column} IS NULL`;
}

/** The next products after a position, or the first ones. */
export function pageAfter(filters: Filters, sort: Sort, position: Position | null, limit: number): [string, Values] {
  const values: Values = { limit };
  const from = matches(filters, values);
  const where = position === null ? "" : `WHERE ${beyond(ORDERS[sort], position, values)}`;
  return [`SELECT * FROM (${from}) ${where} ORDER BY ${orderBy(ORDERS[sort])} LIMIT :limit`, values];
}

/** The products of a page by its number, the old way. */
export function pageByNumber(filters: Filters, sort: Sort, page: number, limit: number): [string, Values] {
  const values: Values = { limit, skip: (page - 1) * limit };
  const from = matches(filters, values);
  return [`SELECT * FROM (${from}) ORDER BY ${orderBy(ORDERS[sort])} LIMIT :limit OFFSET :skip`, values];
}

export function countAll(filters: Filters): [string, Values] {
  const values: Values = {};
  return [`SELECT COUNT(*) AS n FROM (${matches(filters, values)})`, values];
}

export function countBy(filters: Filters, column: "category" | "brand"): [string, Values] {
  const values: Values = {};
  return [`SELECT ${column} AS name, COUNT(*) AS n FROM (${matches(filters, values)}) GROUP BY ${column} ORDER BY ${column}`,
    values];
}

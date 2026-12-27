/** How many products match for each category and brand. The page shows these beside its filters. */
import type { Tools } from "./page.ts";
import type { Filters } from "./query.ts";
import { countBy } from "./sql.ts";

export interface Facets {
  categories: Record<string, number>;
  brands: Record<string, number>;
}

export function facets(tools: Tools, filters: Filters): Facets {
  const count = (column: "category" | "brand"): Record<string, number> => {
    const [sql, values] = countBy(filters, column);
    const rows = tools.db.prepare(sql).all(values) as unknown as { name: string; n: number }[];
    return Object.fromEntries(rows.map(({ name, n }) => [name, n]));
  };
  return { categories: count("category"), brands: count("brand") };
}

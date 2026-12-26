/** The catalog: a SQLite file from the back office, or for local work one in memory that is filled from data/. */
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

/** A row of the table products, as SQLite gives it. The names for sorting and searching are made when it is filled. */
export interface ProductRow {
  id: string;
  name: string;
  sort_name: string;
  brand: string;
  sort_brand: string;
  category: string;
  tags: string;
  price_cents: number | null;
  stock: number;
  added_on: string;
}

export type CatalogEntry = Omit<ProductRow, "sort_name" | "sort_brand">;

const SCHEMA = `
  CREATE TABLE products (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    sort_name   TEXT NOT NULL,   -- the name in lower case and without accents
    brand       TEXT NOT NULL,
    sort_brand  TEXT NOT NULL,   -- the brand, in the same way
    category    TEXT NOT NULL,
    tags        TEXT NOT NULL,   -- words with a space between them
    price_cents INTEGER,         -- NULL is "on request"
    stock       INTEGER NOT NULL,
    added_on    TEXT NOT NULL    -- 2026-10-02
  );
  CREATE INDEX products_category ON products (category);
  CREATE INDEX products_added ON products (added_on);
`;

export function sortName(name: string): string {
  return name.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

export function catalogInMemory(products: CatalogEntry[]): DatabaseSync {
  const db = new DatabaseSync(":memory:");
  db.exec(SCHEMA);
  const insert = db.prepare("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)");
  for (const p of products) {
    insert.run(p.id, p.name, sortName(p.name), p.brand, sortName(p.brand), p.category, p.tags, p.price_cents, p.stock,
      p.added_on);
  }
  return db;
}

export function openCatalog(file: string | null): DatabaseSync {
  if (file !== null) return new DatabaseSync(file, { readOnly: true });
  return catalogInMemory(JSON.parse(readFileSync(new URL("../../../data/catalog.json", import.meta.url), "utf8")));
}

/** Makes and reads cursors: <what it holds>.<signature> (docs/cursors.md, "What a cursor holds"). */
import { createHash, createHmac, timingSafeEqual } from "node:crypto";
import { badCursor, cursorExpired, cursorMismatch } from "../errors.ts";
import type { SearchQuery } from "./query.ts";
import type { Position } from "./sql.ts";

const VERSION = 1;
const LIFETIME_SECONDS = 24 * 60 * 60;

type Content = [version: number, search: string, madeAt: number, value: string | number | null, id: string];

function sign(content: string, secret: string): string {
  return createHmac("sha256", secret).update(content).digest("base64").slice(0, 22);
}

function isSigned(content: string, signature: string, secret: string): boolean {
  const wanted = Buffer.from(sign(content, secret));
  const got = Buffer.from(signature);
  return got.length === wanted.length && timingSafeEqual(got, wanted);
}

/** The same for two requests of the same search. The limit may differ. */
function fingerprint(query: SearchQuery): string {
  const search = [
    query.shop,
    query.q,
    query.category,
    query.brand,
    query.minPrice,
    query.maxPrice,
    query.addedSince,
    query.sort,
  ];
  return createHash("sha256").update(JSON.stringify(search)).digest("base64url").slice(0, 12);
}

export function writeCursor(query: SearchQuery, position: Position, secret: string, now: Date): string {
  const madeAt = Math.floor(now.getTime() / 1000);
  const content: Content = [VERSION, fingerprint(query), madeAt, position.value, position.id];
  const text = Buffer.from(JSON.stringify(content), "utf8").toString("base64url");
  return `${text}.${sign(text, secret)}`;
}

/** The position in a cursor that came with this query. */
export function readCursor(cursor: string, query: SearchQuery, secret: string, now: Date): Position {
  const [text = "", signature = "", ...rest] = cursor.split(".");
  if (rest.length > 0 || !isSigned(text, signature, secret)) throw badCursor();
  const [version, search, madeAt, value, id] = JSON.parse(Buffer.from(text, "base64url").toString("utf8")) as Content;
  if (version !== VERSION) throw cursorExpired();
  if (search !== fingerprint(query)) throw cursorMismatch();
  if (now.getTime() / 1000 - madeAt > LIFETIME_SECONDS) throw cursorExpired();
  return { value, id };
}

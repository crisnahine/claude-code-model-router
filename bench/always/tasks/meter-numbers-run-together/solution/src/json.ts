/** The fields that hold the number on a meter's plate. It can have 19 digits, and a `number` is exact for 15 only. */
const PLATE_FIELDS = new Set(["meter", "replaces"]);

/** Like JSON.parse, but the number of a meter comes as a bigint, with all its digits. */
export function parseExact(text: string): any {
  const revive = (key: string, value: unknown, context?: { source?: string }) =>
    PLATE_FIELDS.has(key) && typeof value === "number" && /^-?\d+$/.test(context?.source ?? "") ? BigInt(context!.source!) : value;
  return JSON.parse(text, revive as (key: string, value: unknown) => unknown);
}

/** Like JSON.stringify, with each bigint written as a plain JSON number. */
export function writeExact(value: unknown): string {
  const raw = (JSON as unknown as { rawJSON(text: string): unknown }).rawJSON;
  return JSON.stringify(value, (_key, each) => (typeof each === "bigint" ? raw(String(each)) : each), 1);
}

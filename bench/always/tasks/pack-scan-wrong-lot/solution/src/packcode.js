import { dayFrom, useByFrom } from "./dates.js";
import { UnreadableCode } from "./errors.js";

const SEPARATOR = "\x1d";

// Identifier -> [name, what the field looks like, its length when that is always the same].
const FIELDS = {
  "01": ["article", /^\d{14}$/, 14],
  11: ["made", /^\d{6}$/, 6],
  17: ["useBy", /^\d{6}$/, 6],
  10: ["lot", /^[A-Za-z0-9./_-]{1,20}$/],
  21: ["serial", /^[A-Za-z0-9./_-]{1,20}$/],
  30: ["pieces", /^\d{1,8}$/],
  240: ["reference", /^[A-Za-z0-9./_-]{1,30}$/],
  710: ["priceListNumber", /^[A-Za-z0-9./_-]{1,20}$/],
};

function calendar(text, read) {
  if (text === undefined) return null;
  const day = read(text);
  if (day === null) throw new UnreadableCode(`${text} is no day`);
  return day;
}

/** The fields of a code by name, as they stand in it. */
function fieldsOf(code) {
  const found = {};
  let at = 0;
  while (at < code.length) {
    if (code[at] === SEPARATOR) {
      at += 1;
      continue;
    }
    const id = [code.slice(at, at + 2), code.slice(at, at + 3)].find((text) => Object.hasOwn(FIELDS, text));
    if (!id) throw new UnreadableCode(`no field starts with ${code.slice(at, at + 3)}`);
    const [name, looks, length] = FIELDS[id];
    const start = at + id.length;
    const separator = code.indexOf(SEPARATOR, start);
    const end = length ? start + length : separator < 0 ? code.length : separator;
    const value = code.slice(start, end);
    if (!looks.test(value)) throw new UnreadableCode(`${value} is no value for ${id}`);
    found[name] = value;
    at = end;
  }
  return found;
}

/**
 * Read the code of a pack (docs/pack-codes.md). A field that the code doesn't have is null.
 * @returns {{article: ?string, useBy: ?string, made: ?string, lot: ?string, serial: ?string, pieces: ?number}}
 */
export function readPackCode(code) {
  if (!code) throw new UnreadableCode("the code is empty");
  const found = fieldsOf(code);
  return {
    article: found.article ?? null,
    useBy: calendar(found.useBy, useByFrom),
    made: calendar(found.made, dayFrom),
    lot: found.lot ?? null,
    serial: found.serial ?? null,
    pieces: found.pieces === undefined ? null : Number(found.pieces),
  };
}

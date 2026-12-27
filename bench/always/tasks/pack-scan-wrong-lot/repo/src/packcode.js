import { dayFrom, useByFrom } from "./dates.js";
import { UnreadableCode } from "./errors.js";

// Behind a lot, a serial number and the like comes the next field or the end of the code.
const NEXT = "(?=17\\d{6}|11\\d{6}|01\\d{14}|10[A-Z]|21\\d{4}|$)";
const CHARACTERS = "[A-Za-z0-9./_-]";

const ARTICLE = /01(\d{14})/;
const USE_BY = /17(\d{6})/;
const MADE = /11(\d{6})/;
const LOT = new RegExp(`10(${CHARACTERS}{1,20}?)${NEXT}`);
const SERIAL = new RegExp(`21(${CHARACTERS}{1,20}?)${NEXT}`);
const PIECES = /30(\d{1,8})$/;

/** Cut the first field that looks like `pattern` out of what is left of the code. */
function cut(rest, pattern) {
  const found = pattern.exec(rest.text);
  if (!found) return null;
  rest.text = rest.text.slice(0, found.index) + rest.text.slice(found.index + found[0].length);
  return found[1];
}

function calendar(text, read) {
  if (text === null) return null;
  const day = read(text);
  if (day === null) throw new UnreadableCode(`${text} is no day`);
  return day;
}

/**
 * Read the code of a pack (docs/pack-codes.md). A field that the code doesn't have is null.
 * @returns {{article: ?string, useBy: ?string, made: ?string, lot: ?string, serial: ?string, pieces: ?number}}
 */
export function readPackCode(code) {
  if (!code) throw new UnreadableCode("the code is empty");
  const rest = { text: code };
  const article = cut(rest, ARTICLE);
  const useBy = calendar(cut(rest, USE_BY), useByFrom);
  const made = calendar(cut(rest, MADE), dayFrom);
  const lot = cut(rest, LOT);
  const serial = cut(rest, SERIAL);
  const pieces = cut(rest, PIECES);
  return { article, useBy, made, lot, serial, pieces: pieces === null ? null : Number(pieces) };
}

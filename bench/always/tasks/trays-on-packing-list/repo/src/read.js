import { readFileSync } from "node:fs";
import { join } from "node:path";

export class ReadError extends Error {}

/** The orders of a day with the products and shops that they are about. */
export function readDay(folder, date) {
  return {
    date,
    products: JSON.parse(read(join(folder, "products.json"))),
    shops: JSON.parse(read(join(folder, "shops.json"))),
    orders: orders(read(join(folder, "orders", `${date}.csv`))),
  };
}

function read(path) {
  try {
    return readFileSync(path, "utf8");
  } catch (error) {
    if (error.code === "ENOENT") throw new ReadError(`no such file: ${path}`);
    throw error;
  }
}

/** Rows of shop, product and pieces. A shop that orders again later in the day gets another row. */
function orders(text) {
  const [, ...lines] = text.split(/\r?\n/).filter((line) => line.trim() !== "");
  return lines.map((line, index) => {
    const [shop, product, pieces] = line.split(",").map((cell) => cell.trim());
    if (!/^\d+$/.test(pieces ?? "")) throw new ReadError(`order ${index + 1} has no number of pieces: ${line}`);
    return { shop, product, pieces: Number(pieces) };
  });
}

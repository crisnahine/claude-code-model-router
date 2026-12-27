import { Refused } from "./errors.js";
import { readJson, writeJson } from "./store.js";

/**
 * The batches and movements of a data folder (docs/stock.md). Changes are made on the object that `openStock` returns and reach the
 * files with `saveStock`.
 */
export function openStock(folder) {
  return { folder, batches: readJson(folder, "batches.json"), movements: readJson(folder, "movements.json", []) };
}

export function saveStock(stock) {
  writeJson(stock.folder, "batches.json", stock.batches);
  writeJson(stock.folder, "movements.json", stock.movements);
}

export function batchesOf(stock, article) {
  return stock.batches.filter((batch) => batch.article === article);
}

export function findBatch(stock, article, lot) {
  const batch = stock.batches.find((each) => each.article === article && each.lot === lot);
  if (!batch) throw new Refused("unknown-batch", `there is no batch ${lot} of ${article}`);
  return batch;
}

/** Change the pieces of a batch and write the movement for it. */
export function book(stock, batch, { kind, pieces, ref = null, now }) {
  if (pieces === 0) return;
  if (batch.pieces + pieces < 0) throw new Refused("not-enough", `batch ${batch.lot} has only ${batch.pieces} pieces`);
  batch.pieces += pieces;
  const last = stock.movements.at(-1);
  const number = last ? Number(last.id.slice(2)) + 1 : 1;
  stock.movements.push({
    id: `M-${String(number).padStart(6, "0")}`,
    at: now,
    kind,
    article: batch.article,
    lot: batch.lot,
    pieces,
    ref,
  });
}

export function receive(stock, article, { lot, expires, pieces, now }) {
  let batch = batchesOf(stock, article.id).find((each) => each.lot === lot);
  if (batch && batch.expires !== expires) throw new Refused("other-date", `batch ${lot} expires on ${batch.expires}`);
  if (!batch) {
    batch = { article: article.id, lot, expires, received: now.slice(0, 10), pieces: 0, status: "free" };
    stock.batches.push(batch);
  }
  book(stock, batch, { kind: "received", pieces, now });
  return batch;
}

export function count(stock, batch, { pieces, now }) {
  book(stock, batch, { kind: "counted", pieces: pieces - batch.pieces, now });
  return batch;
}

export function setStatus(batch, status) {
  batch.status = status;
  return batch;
}

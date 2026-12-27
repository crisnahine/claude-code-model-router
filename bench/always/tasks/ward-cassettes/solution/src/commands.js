import { readFileSync } from "node:fs";
import { findArticle, loadArticles } from "./articles.js";
import { fillCassette, planCassette, returnDoses, showCassette } from "./cassettes.js";
import { UsageError } from "./errors.js";
import { describe, loadPrescriptions } from "./prescriptions.js";
import { batchesOf, count, findBatch, openStock, receive, saveStock, setStatus } from "./stock.js";
import { checkDay } from "./times.js";
import { findWard, patientsOn } from "./wards.js";

function whole(text) {
  if (!/^\d{1,6}$/.test(text)) throw new UsageError(`${text} is no number of pieces`);
  return Number(text);
}

function changeBatch({ folder }, article, lot, change) {
  const stock = openStock(folder);
  const batch = change(stock, findBatch(stock, findArticle(loadArticles(folder), article).id, lot));
  saveStock(stock);
  return batch;
}

function readReturns(path) {
  let entries;
  try {
    entries = JSON.parse(readFileSync(path, "utf8"));
  } catch {
    throw new UsageError(`can't read ${path} as JSON`);
  }
  if (!Array.isArray(entries)) throw new UsageError(`${path} isn't a list`);
  return entries;
}

/** name -> [what it takes, what it does with ({folder, now}, ...what it takes)]. What it returns is printed. */
export const COMMANDS = {
  prescriptions: [
    ["ward"],
    ({ folder }, ward) => {
      const beds = new Map(patientsOn(folder, findWard(folder, ward)).map((patient) => [patient.id, patient.bed]));
      return loadPrescriptions(folder)
        .filter((prescription) => beds.has(prescription.patient))
        .map((prescription) => ({ bed: beds.get(prescription.patient), text: describe(prescription) }));
    },
  ],
  stock: [
    ["article"],
    ({ folder }, article) => batchesOf(openStock(folder), findArticle(loadArticles(folder), article).id),
  ],
  receive: [
    ["article", "lot", "expires", "pieces"],
    ({ folder, now }, id, lot, expires, pieces) => {
      const article = findArticle(loadArticles(folder), id);
      const stock = openStock(folder);
      const batch = receive(stock, article, { lot, expires: checkDay(expires), pieces: whole(pieces), now });
      saveStock(stock);
      return batch;
    },
  ],
  count: [
    ["article", "lot", "pieces"],
    (context, article, lot, pieces) =>
      changeBatch(context, article, lot, (stock, batch) => count(stock, batch, { pieces: whole(pieces), now: context.now })),
  ],
  block: [
    ["article", "lot"],
    (context, article, lot) => changeBatch(context, article, lot, (_, batch) => setStatus(batch, "blocked")),
  ],
  free: [
    ["article", "lot"],
    (context, article, lot) => changeBatch(context, article, lot, (_, batch) => setStatus(batch, "free")),
  ],
  "cassette plan": [["ward", "day"], planCassette],
  "cassette fill": [["ward", "day"], fillCassette],
  "cassette show": [["ward", "day"], showCassette],
  "cassette return": [["ward", "day", "file"], (context, ward, day, file) => returnDoses(context, ward, day, readReturns(file))],
};

import { loadArticles } from "./articles.js";
import { Refused } from "./errors.js";
import { bestWay } from "./pieces.js";
import { loadPrescriptions } from "./prescriptions.js";
import { dosesDue, within } from "./schedule.js";
import { batchesOf, book, findBatch, openStock, saveStock } from "./stock.js";
import { readJson, writeJson } from "./store.js";
import { addDays, checkDay, dayOf } from "./times.js";
import { findWard, patientsOn } from "./wards.js";

const SWALLOWED = ["tablet", "capsule"];

/** Compare by one key after the other. */
const by = (...keys) => (a, b) => {
  for (const key of keys) {
    if (key(a) !== key(b)) return key(a) < key(b) ? -1 : 1;
  }
  return 0;
};

const LISTED = by((d) => d.bed, (d) => d.due, (d) => d.prescription);
const SERVED = by((d) => (d.prescription.critical ? 0 : 1), (d) => d.due, (d) => d.bed, (d) => d.prescription.id);

const fileOf = (ward, day) => `cassettes/${ward}-${day}.json`;
const refOf = (ward, day) => `${ward} ${day}`;

function readCassette(folder, wardId, day) {
  const ward = findWard(folder, wardId);
  checkDay(day);
  return { ward, kept: readJson(folder, fileOf(ward.id, day), null) };
}

/** What is left of the batches that can be used for a cassette, while its doses are served (docs/cassettes.md, section 5). */
class Shelf {
  constructor(stock, lastDay) {
    this.stock = stock;
    this.lastDay = lastDay;
    this.taken = new Map();
  }

  left(batch) {
    return batch.pieces - (this.taken.get(batch) ?? 0);
  }

  batches(article) {
    return batchesOf(this.stock, article.id)
      .filter((batch) => batch.status === "free" && batch.expires >= this.lastDay)
      .sort(by((b) => b.expires, (b) => b.received, (b) => b.lot));
  }

  available(article, critical) {
    const pieces = this.batches(article).reduce((sum, batch) => sum + this.left(batch), 0);
    return Math.max(critical ? pieces : pieces - article.reserve, 0);
  }

  take(article, pieces, half) {
    const entries = [];
    let open = pieces;
    for (const batch of this.batches(article)) {
      const count = Math.min(open, this.left(batch));
      if (count === 0) continue;
      this.taken.set(batch, (this.taken.get(batch) ?? 0) + count);
      entries.push({ article: article.id, lot: batch.lot, count, half });
      open -= count;
    }
    return entries;
  }
}

function serve(dose, prescription, articles, shelf) {
  const fitting = articles
    .filter((article) => article.substance === prescription.substance && article.form === prescription.form)
    .sort((a, b) => b.strength - a.strength);
  const keep = fitting[0]?.keep ?? "shelf";
  if (keep !== "shelf") return { list: "handouts", entry: { ...dose, keep } };
  const way = bestWay(fitting, dose.dose, (article) => shelf.available(article, prescription.critical));
  if (!way) {
    const reason = bestWay(fitting, dose.dose, () => Infinity) ? "out-of-stock" : "cannot-be-made";
    return { list: "left", entry: { ...dose, reason } };
  }
  const pieces = fitting.flatMap((article, n) => [
    ...shelf.take(article, way.whole[n], false),
    ...shelf.take(article, way.half === n ? 1 : 0, true),
  ]);
  return { list: "doses", entry: { ...dose, pieces } };
}

function reasonToLeave({ due }, prescription, patient) {
  if (within(prescription.pauses, due)) return "paused";
  if (within(patient.away, due)) return "away";
  if (!prescription.critical && SWALLOWED.includes(prescription.form) && within(patient.fasting, due)) return "fasting";
  return null;
}

/** Work a cassette out. Returns it with what it takes: a map from batch to pieces. */
function work(folder, ward, day, stock) {
  const from = `${day}T${ward.cassetteFrom}`;
  const to = `${addDays(day, 1)}T${ward.cassetteFrom}`;
  const patients = new Map(patientsOn(folder, ward).map((patient) => [patient.id, patient]));
  const articles = loadArticles(folder);
  const shelf = new Shelf(stock, dayOf(to));
  const cassette = { ward: ward.id, day, from, to, doses: [], handouts: [], left: [] };

  const due = loadPrescriptions(folder)
    .filter((prescription) => patients.has(prescription.patient))
    .flatMap((prescription) => {
      const { bed } = patients.get(prescription.patient);
      return dosesDue(prescription, from, to).map((each) => ({ ...each, bed, prescription }));
    })
    .sort(SERVED);

  for (const { prescription, bed, due: time, dose: amount } of due) {
    const patient = patients.get(prescription.patient);
    const dose = { prescription: prescription.id, patient: patient.id, bed, due: time, dose: amount };
    const reason = reasonToLeave(dose, prescription, patient);
    const { list, entry } = reason ? { list: "left", entry: { ...dose, reason } } : serve(dose, prescription, articles, shelf);
    cassette[list].push(entry);
  }
  for (const list of ["doses", "handouts", "left"]) cassette[list].sort(LISTED);
  return { cassette, taken: shelf.taken };
}

const inOrder = by((entry) => entry.article, (entry) => entry.lot);

export function planCassette({ folder }, wardId, day) {
  const { ward, kept } = readCassette(folder, wardId, day);
  if (kept) throw new Refused("already-filled", `the cassette ${refOf(ward.id, day)} is filled`);
  return work(folder, ward, day, openStock(folder)).cassette;
}

export function fillCassette({ folder, now }, wardId, day) {
  const { ward, kept } = readCassette(folder, wardId, day);
  if (kept) throw new Refused("already-filled", `the cassette ${refOf(ward.id, day)} is filled`);
  if (now >= `${day}T${ward.cassetteFrom}`) throw new Refused("too-late", `the cassette ${refOf(ward.id, day)} has begun`);
  const stock = openStock(folder);
  const { cassette, taken } = work(folder, ward, day, stock);
  for (const batch of [...taken.keys()].sort(inOrder)) {
    book(stock, batch, { kind: "cassette", pieces: -taken.get(batch), ref: refOf(ward.id, day), now });
  }
  saveStock(stock);
  writeJson(folder, fileOf(ward.id, day), cassette);
  return cassette;
}

export function showCassette({ folder }, wardId, day) {
  const { ward, kept } = readCassette(folder, wardId, day);
  if (!kept) throw new Refused("not-filled", `the cassette ${refOf(ward.id, day)} isn't filled`);
  return kept;
}

/** Add pieces of a batch to the entry that a list has for it. */
function add(list, { article, lot, count }) {
  const entry = list.find((each) => each.article === article && each.lot === lot);
  if (entry) entry.count += count;
  else list.push({ article, lot, count });
}

export function returnDoses(context, wardId, day, entries) {
  const { folder, now } = context;
  const cassette = showCassette(context, wardId, day);
  const stock = openStock(folder);
  const back = [];
  const destroyed = [];
  for (const { prescription, due } of entries) {
    const dose = cassette.doses.find((each) => each.prescription === prescription && each.due === due);
    if (!dose) throw new Refused("unknown-dose", `there is no dose of ${prescription} at ${due}`);
    if (dose.returned) throw new Refused("already-returned", `${prescription} at ${due} came back before`);
    dose.returned = now;
    for (const piece of dose.pieces) {
      const batch = findBatch(stock, piece.article, piece.lot);
      const good = !piece.half && batch.status === "free" && batch.expires >= dayOf(now);
      add(good ? back : destroyed, piece);
    }
  }
  back.sort(inOrder);
  destroyed.sort(inOrder);
  for (const { article, lot, count } of back) {
    book(stock, findBatch(stock, article, lot), { kind: "return", pieces: count, ref: refOf(wardId, day), now });
  }
  saveStock(stock);
  writeJson(folder, fileOf(wardId, day), cassette);
  return { back, destroyed };
}

import { headOf } from "../products.js";
import { allergensIn, tracesIn } from "./allergens.js";
import { contentsOf } from "./contents.js";

const LITTLE = 0.02;

/** The lines of a product's label on a day. The rules, and the numbers of the sections, are in docs/labels.md. */
export function labelLines(book, code, date) {
  const contents = contentsOf(book, code, date);
  const percentages = percentagesOf(contents);
  const lines = [headOf(contents.product), `Ingredients: ${ownList(contents, percentages)}.`];
  const traces = tracesIn(book, contents, date);
  if (traces.length > 0) lines.push(`May contain ${enumerated(traces.map((allergen) => allergen.toUpperCase()))}.`);
  return lines;
}

/** Sections 4.1 and 4.2: heaviest first, and at the end what there's little of. */
function ownList({ list, finished }, percentages) {
  const entries = entriesOf(list);
  const isLittle = (entry) => entry.grams / finished < LITTLE;
  const most = entries.filter((entry) => !isLittle(entry)).sort(byWeight);
  const least = entries.filter(isLittle).sort(byAlphabet);
  return printed([...most, ...least], finished, percentages);
}

/** A list with the additives of one class as one entry (section 5.2). */
function entriesOf(list) {
  const entries = [];
  const classes = new Map();
  for (const thing of list) {
    if (thing.class === undefined) {
      entries.push({ key: plain(thing.name), grams: thing.grams, thing });
    } else if (classes.has(thing.class)) {
      const entry = classes.get(thing.class);
      entry.grams += thing.grams;
      entry.additives.push(thing);
    } else {
      const entry = { key: thing.class, grams: thing.grams, additives: [thing] };
      classes.set(thing.class, entry);
      entries.push(entry);
    }
  }
  return entries;
}

/** Entries as text. They're printed from left to right, so the first place of a name takes its percentage. */
function printed(entries, finished, percentages) {
  const texts = entries.map(({ key, thing, additives }) => {
    if (additives !== undefined) {
      const sorted = additives.map((one) => ({ ...one, key: plain(one.name) })).sort(byWeight);
      const names = sorted.map((one) => nameText(one.name, percentages));
      return `${key}${names.length > 1 ? "s" : ""}: ${names.join(", ")}`;
    }
    return nameText(thing.name, percentages) + bracketsOf(thing, finished, percentages);
  });
  return texts.join(", ");
}

/** What stands behind the name of a compound: its list or, if there's little of it, its allergens (section 4.3). */
function bracketsOf({ list, grams }, finished, percentages) {
  if (list === undefined) return "";
  if (grams / finished >= LITTLE) return ` (${printed(entriesOf(list).sort(byWeight), finished, percentages)})`;
  const allergens = allergensIn(list).map((allergen) => allergen.toUpperCase());
  return allergens.length > 0 ? ` (contains ${allergens.join(", ")})` : "";
}

function nameText(name, percentages) {
  const text = name.replace(/\[([^\]]*)\]/g, (_, allergen) => allergen.toUpperCase());
  if (!percentages.has(name)) return text;
  const percentage = percentages.get(name);
  percentages.delete(name);
  return `${text} ${percentage}%`;
}

/** Section 6: how much there is of each name that the product stresses, at any depth. */
function percentagesOf({ product, list, finished }) {
  const gramsIn = (things, name) =>
    things.reduce((sum, thing) => sum + (thing.name === name ? thing.grams : 0) + gramsIn(thing.list ?? [], name), 0);
  const percentage = (name) => Math.max(1, Math.round((100 * gramsIn(list, name)) / finished));
  return new Map((product.stressed ?? []).map((name) => [name, percentage(name)]));
}

function plain(name) {
  return name.replace(/[[\]]/g, "").toLowerCase();
}

function byAlphabet(a, b) {
  return a.key < b.key ? -1 : a.key > b.key ? 1 : 0;
}

function byWeight(a, b) {
  return b.grams - a.grams || byAlphabet(a, b);
}

function enumerated(words) {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

import { addUp, inTrays, trayText } from "./trays.js";

const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

/** The list as the night shift gets it on paper, in trays: `products` says how many pieces go on one. */
export function printList({ date, tours }, products) {
  const perTray = new Map(products.map((product) => [product.name, product.perTray]));
  const packed = ({ product, pieces }) => inTrays(pieces, perTray.get(product));
  const lines = [`Packing list for ${longDate(date)}`];
  if (tours.length === 0) lines.push("", "Nothing to pack.");
  for (const { tour, stops, load } of tours) {
    lines.push("", `Tour ${tour}`);
    for (const { shop, items } of stops) lines.push("", `  ${shop}`, ...rows(items, packed));
    // No tray holds pieces for two shops, so the van's trays are those of its shops, not the total put on trays anew.
    const items = stops.flatMap((stop) => stop.items);
    const onVan = ({ product }) => addUp(items.filter((item) => item.product === product).map(packed));
    lines.push("", `  On the van of tour ${tour}`, ...rows(load, onVan));
  }
  return `${lines.join("\n")}\n`;
}

function rows(items, packed) {
  return items.map((item) => `    ${item.product.padEnd(28)}${trayText(packed(item)).padStart(16)}`);
}

function longDate(date) {
  const [year, month, day] = date.split("-").map(Number);
  const weekday = DAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
  return `${weekday} ${day} ${MONTHS[month - 1]} ${year}`;
}

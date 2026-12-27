const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

/** The list as the night shift gets it on paper. */
export function printList({ date, tours }) {
  const lines = [`Packing list for ${longDate(date)}`];
  if (tours.length === 0) lines.push("", "Nothing to pack.");
  for (const { tour, stops, load } of tours) {
    lines.push("", `Tour ${tour}`);
    for (const { shop, items } of stops) lines.push("", `  ${shop}`, ...rows(items));
    lines.push("", `  On the van of tour ${tour}`, ...rows(load));
  }
  return `${lines.join("\n")}\n`;
}

function rows(items) {
  return items.map((item) => `    ${item.product.padEnd(28)}${String(item.pieces).padStart(6)}`);
}

function longDate(date) {
  const [year, month, day] = date.split("-").map(Number);
  const weekday = DAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
  return `${weekday} ${day} ${MONTHS[month - 1]} ${year}`;
}

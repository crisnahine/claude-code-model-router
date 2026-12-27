// Prints a delivery note as the lists have it, with the names written out: node tools/note.js DN-30479
import { deliveryLines, readRows } from "./records.js";

const [number] = process.argv.slice(2);
const lines = deliveryLines().filter((line) => line.note === number);
if (lines.length === 0) {
  console.error(number === undefined ? "usage: node tools/note.js <number>" : `no such note: ${number}`);
  process.exit(2);
}
const names = (file) => new Map(readRows("registers", file).map((row) => [row.code, row.name]));
const [companies, items] = [names("companies.csv"), names("items.csv")];
const [{ seller, dispatched, arrived, bakery }] = lines;
console.log(`${number} from ${companies.get(seller)} to ${bakery}, dispatched ${dispatched}, arrived ${arrived}`);
for (const { line, item, kg, lot, producer, made_at, booked } of lines) {
  console.log(`  ${line}. ${items.get(item)}, ${kg} kg, lot ${lot}, ${companies.get(producer)} (${made_at}), booked as ${booked}`);
}

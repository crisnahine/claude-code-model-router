#!/usr/bin/env node
// Everything that the files have about one bike, as it stands there.  node bin/bike.js <bike>
import { readBikes, readHires, readWorkshop } from '../src/files.js';

const id = process.argv[2];
const bike = readBikes().find((one) => one.bike === id);
if (!bike) {
  console.error('usage: node bin/bike.js <bike>');
  process.exit(2);
}
console.log(`${id}  ${bike.kind}, front ${bike.front}, rear ${bike.rear}`);
const lines = [];
for (const one of readHires()) {
  if (one.bike !== id) continue;
  const note = one.state === 'ok' ? '' : `  ${one.state}`;
  lines.push([one.out, `hire ${one.hire} out at ${one.km_out}${note}`], [one.back, `hire ${one.hire} back at ${one.km_back}${note}`]);
}
for (const one of readWorkshop()) {
  if (one.bike !== id) continue;
  const words = [`#${one.entry}`, one.what, one.wheel, one.tyre, `at ${one.km}`, one.corrects && `corrects #${one.corrects}`];
  lines.push([one.time, words.filter(Boolean).join(' ')]);
}
lines.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
for (const [time, text] of lines) console.log(`${time}  ${text}`);

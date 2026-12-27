#!/usr/bin/env node
// node bin/night.js <address of the gateway> <number of stations>
import { clock } from '../src/clock.js';
import { createDispatcher } from '../src/dispatcher.js';
import { createLink } from '../src/link.js';
import { nightRound } from '../src/night.js';

const [gateway, count] = process.argv.slice(2);
if (!gateway || !(Number(count) > 0)) {
  console.error('usage: node bin/night.js <address of the gateway> <number of stations>');
  process.exit(2);
}
const giveUp = new AbortController();
process.once('SIGINT', () => giveUp.abort(new Error('stopped by hand')));
const docks = createDispatcher({ link: createLink(gateway), clock, lines: 4 });
const { bikes, silent } = await nightRound(docks, Array.from({ length: Number(count) }, (_, i) => i + 1), { signal: giveUp.signal });
await docks.close();
for (const [bike, station] of bikes) console.log(`${bike}\t${station}`);
if (silent.length) console.error(`no answer from ${silent.join(', ')}`);

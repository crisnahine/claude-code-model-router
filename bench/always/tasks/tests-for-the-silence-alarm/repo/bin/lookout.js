#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { Calls } from '../lookout/calls.js';
import { clips, command } from '../lookout/clips.js';
import { DeadAirWatch } from '../lookout/dead-air.js';
import { readMeter } from '../lookout/meter.js';
import { readPlanned } from '../lookout/planned.js';
import { Roster } from '../lookout/roster.js';

const [what, file] = process.argv.slice(2);
if (!['watch', 'clip'].includes(what) || !file) {
  console.error('usage: lookout watch|clip METER-FILE');
  process.exit(2);
}
const data = (name) => JSON.parse(readFileSync(new URL(`../data/${name}`, import.meta.url), 'utf8'));
const watch = new DeadAirWatch({ planned: readPlanned(data('planned.json')) });
const events = readMeter(readFileSync(file, 'utf8')).flatMap(({ at, db }) => watch.level(at, db));
if (what === 'clip') {
  for (const clip of clips(events)) console.log(command(clip));
} else {
  const calls = new Calls(new Roster(data('duty.json')));
  for (const event of events) {
    const { to, text } = calls.for(event);
    console.log(`${to.join(', ')}: ${text}`);
  }
}

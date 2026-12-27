import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createDispatcher } from '../src/dispatcher.js';
import { freeBikes, takeOut } from '../src/hire.js';
import { nightRound } from '../src/night.js';
import { fakeClock } from './helpers.js';

// Stations that answer at once. Station 3 has no power.
const link = {
  async send(station, command) {
    if (station === 3) throw Object.assign(new Error('no power'), { code: 'STATION' });
    return command.do === 'state' ? { docks: [`B-${station}01`, null, `B-${station}03`] } : { bike: `B-${station}0${command.dock}` };
  },
};

test('the round finds the bikes, and names the stations that are silent', async () => {
  const docks = createDispatcher({ link, clock: fakeClock(), lines: 2 });
  const { bikes, silent } = await nightRound(docks, [1, 2, 3, 4], { signal: new AbortController().signal });
  assert.deepEqual([...bikes], [['B-101', 1], ['B-103', 1], ['B-201', 2], ['B-203', 2], ['B-401', 4], ['B-403', 4]]);
  assert.deepEqual(silent, [3]);
  await docks.close();
});

test('a bike goes out', async () => {
  const docks = createDispatcher({ link, clock: fakeClock(), lines: 2 });
  assert.equal(await takeOut(docks, 2, 3), 'B-203');
  assert.equal(await freeBikes(docks, 2), 2);
  await docks.close();
});

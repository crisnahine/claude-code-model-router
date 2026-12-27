import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bringBack } from '../src/desk.js';
import { openHut } from '../src/hut.js';

const at = (text) => ({ now: () => new Date(text) });

test('a bike comes back to the mill in time', async () => {
  const hut = await openHut('mill', at('2026-10-10T15:00:00Z'));
  bringBack(hut, 2211, ['S-26', 'S-27']);
  assert.equal(hut.free, 2);
  assert.equal(hut.hires.get(2211).stars, 1);
  assert.equal(hut.hires.get(2211).card, null);
});

test('a wheel is paid for, less the deposit', async () => {
  const hut = await openHut('dunes', at('2026-10-10T16:20:00Z'));
  bringBack(hut, 2198, ['S-31'], { 'S-31': 'wheel' });
  assert.deepEqual(hut.hires.get(2198).charges, [{ what: 'wheel', cents: 6500 }]);
  assert.deepEqual(hut.outbox, [{ to: 'teun@example.org', text: 'There is something left to pay.' }]);
  assert.deepEqual(hut.tickets.filter((one) => one.damage), [{ bike: 'S-31', damage: 'wheel' }]);
});

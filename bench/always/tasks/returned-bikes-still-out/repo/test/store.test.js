import assert from 'node:assert/strict';
import { appendFileSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { openShop } from '../src/shop.js';
import { newShop, only } from './helpers.js';

test('the book opens in the morning with what it had in the evening', (t) => {
  const { shop, open, at } = newShop(t);
  shop.giveBack(shop.lend(1, only('T-01', 'child-seat'), '2026-06-01T17:00:00Z'), 'T-01', 31);
  shop.lend(2, [{ bike: 'T-02' }, { bike: 'E-01', extras: ['child-seat'] }], '2026-06-04T17:00:00Z');
  shop.wait(1, 'e-bike', 'L');
  at('2026-06-01T18:30');
  const asked = () => [shop.rack(), shop.bike('E-01'), shop.out(), shop.hire(2), shop.customer(1), shop.extras(), shop.waiting()];
  const evening = asked();
  shop.close();
  const morning = open();
  assert.deepEqual([morning.rack(), morning.bike('E-01'), morning.out(), morning.hire(2), morning.customer(1), morning.extras(), morning.waiting()], evening);
  assert.equal(morning.lend(1, only('T-01'), null), 3);
  assert.throws(() => shop.rack(), /closed/);
});

test('nobody closed the book', (t) => {
  const { shop, open, folder } = newShop(t);
  const hire = shop.lend(1, only('T-01'), '2026-06-02T17:00:00Z');
  appendFileSync(join(folder, 'journal/2026-06.ndjson'), '{"n":10,"at":"2026-06-01T08:0');
  const again = open();
  assert.equal(again.bike('T-01').place, 'out');
  again.giveBack(hire, 'T-01', 40);
  assert.equal(open().bike('T-01').place, 'rack');
  const events = readFileSync(join(folder, 'journal/2026-06.ndjson'), 'utf8').trim().split('\n').map((line) => JSON.parse(line).n);
  assert.deepEqual(events, events.map((_, i) => i + 1));
});

test('an event is missing', (t) => {
  const { shop, folder } = newShop(t);
  shop.lend(1, only('T-01'), null);
  appendFileSync(join(folder, 'journal/2026-07.ndjson'), '{"n":99,"at":"2026-07-01T08:00:00.000Z","type":"paid","customer":1,"cents":100}\n');
  assert.throws(() => openShop(folder), /no event 1\d/);
});

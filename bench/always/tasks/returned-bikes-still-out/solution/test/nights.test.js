import assert from 'node:assert/strict';
import { cpSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { openShop } from '../src/shop.js';
import { pack, unpack } from '../src/store/pack.js';
import { newShop, only } from './helpers.js';

test('what is one object stays one', () => {
  const bike = { id: 'T-01', at: new Date(0) };
  const again = unpack(JSON.parse(JSON.stringify(pack({ bikes: new Map([['T-01', bike]]), hire: { items: [bike], end: Infinity } }))));
  assert.equal(again.hire.items[0], again.bikes.get('T-01'));
  assert.equal(again.hire.end, Infinity);
  assert.deepEqual(again.hire.items[0], bike);
});

test('a hire, a job and a waiting customer over a night', (t) => {
  const { shop, open, at } = newShop(t);
  shop.lend(1, only('T-01', 'child-seat'), '2026-06-02T17:00:00Z');
  shop.lend(1, only('T-03'), null);
  shop.openJob('T-02', 'gears');
  shop.wait(2, 'town', 'M');
  shop.close();
  at('2026-06-02T09:00');
  const next = open();
  next.giveBack(1, 'T-01', 30);
  next.finishJob(1);
  next.changeCustomer(2, { phone: '555 0100' });
  assert.deepEqual(next.rack('town').map(({ bike, km }) => [bike, km]), [['T-01', 30], ['T-02', 0]]);
  assert.equal(next.extras()[0].free, 3);
  assert.equal(next.customer(1).owes, 2400);
  assert.equal(next.waiting()[0].phone, '555 0100');
  assert.deepEqual(next.out().map(({ due, late }) => [due, late]), [[null, 0]]);
});

test('a folder of the version before', (t) => {
  const { folder } = newShop(t);
  rmSync(folder, { recursive: true });
  cpSync(join(fileURLToPath(import.meta.url), '../../data'), folder, { recursive: true });
  assert.equal(openShop(folder).rack().length, 38);
});

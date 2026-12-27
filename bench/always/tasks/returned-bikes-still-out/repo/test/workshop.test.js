import assert from 'node:assert/strict';
import { test } from 'node:test';
import { newShop, only } from './helpers.js';

test('a damaged bike goes to the workshop, and to the rack when the job is done', (t) => {
  const { shop, at } = newShop(t);
  const hire = shop.lend(1, only('T-01'), null);
  at('2026-06-01T15:00');
  shop.giveBack(hire, 'T-01', 12, 'bent rim');
  assert.deepEqual(shop.workshop(), [{ job: 1, bike: 'T-01', km: 12, what: 'bent rim', since: '2026-06-01T15:00:00.000Z' }]);
  assert.equal(shop.rack('town').length, 2);
  shop.finishJob(1);
  assert.deepEqual(shop.workshop(), []);
  assert.equal(shop.rack('town').length, 3);
});

test('a service every 800 km', (t) => {
  const { shop } = newShop(t);
  shop.giveBack(shop.lend(1, only('T-01'), null), 'T-01', 790);
  assert.equal(shop.bike('T-01').kmToService, 10);
  shop.giveBack(shop.lend(1, only('T-01'), null), 'T-01', 25);
  assert.equal(shop.workshop()[0].what, 'service');
  shop.finishJob(1);
  assert.equal(shop.bike('T-01').kmToService, 800);
});

test('the waiting list', (t) => {
  const { shop } = newShop(t);
  shop.lend(1, only('E-01'), null);
  const first = shop.wait(2, 'e-bike', 'L');
  shop.wait(1, 'town', 'M');
  shop.changeCustomer(2, { phone: '555 0190' });
  assert.deepEqual(shop.waiting().map(({ name, phone, free }) => [name, phone, free]), [['Wanda Teale', '555 0190', 0], ['Imre Solberg', '555 0141', 3]]);
  shop.stopWaiting(first);
  assert.equal(shop.waiting().length, 1);
});

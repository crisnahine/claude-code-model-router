import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Refused } from '../src/shop.js';
import { newShop, only } from './helpers.js';

test('a bike goes out and comes back', (t) => {
  const { shop, at } = newShop(t);
  const hire = shop.lend(1, only('T-01', 'child-seat'), '2026-06-01T17:00:00Z');
  assert.deepEqual(shop.rack('town').map((one) => one.bike), ['T-02', 'T-03']);
  assert.equal(shop.bike('T-01').hire, hire);
  assert.equal(shop.extras()[0].free, 2);
  at('2026-06-01T16:00');
  shop.giveBack(hire, 'T-01', 23);
  assert.equal(shop.bike('T-01').place, 'rack');
  assert.equal(shop.bike('T-01').km, 23);
  assert.equal(shop.extras()[0].free, 3);
  assert.equal(shop.customer(1).owes, 1200);
  assert.deepEqual(shop.out(), []);
});

test('a bike that is out is refused', (t) => {
  const { shop } = newShop(t);
  shop.lend(1, only('T-01'), null);
  assert.throws(() => shop.lend(2, only('T-01'), null), Refused);
  assert.throws(() => shop.openJob('T-01', 'bell'), Refused);
  assert.throws(() => shop.lend(2, [{ bike: 'T-02', extras: ['child-seat', 'child-seat', 'child-seat', 'child-seat'] }], null), Refused);
});

test('days begun, and hours begun after the end', (t) => {
  const { shop, at } = newShop(t);
  const hire = shop.lend(1, [{ bike: 'T-01' }, { bike: 'E-01' }], '2026-06-03T08:00:00Z');
  at('2026-06-03T07:30');
  shop.giveBack(hire, 'T-01', 60);
  assert.equal(shop.customer(1).owes, 2 * 1200);
  at('2026-06-03T10:10');
  assert.equal(shop.out()[0].late, 130);
  shop.giveBack(hire, 'E-01', 81);
  assert.equal(shop.hire(hire).fee, 2 * 1200 + 2 * 3200 + 3 * 800);
});

test('a hire without an end is never late', (t) => {
  const { shop, at } = newShop(t);
  const hire = shop.lend(2, only('T-02'), null);
  at('2026-06-11T09:00');
  assert.deepEqual(shop.out(), [{ hire, bike: 'T-02', name: 'Wanda Teale', phone: '555 0177', due: null, late: 0 }]);
  shop.giveBack(hire, 'T-02', 190);
  assert.equal(shop.customer(2).owes, 11 * 1200);
});

test('a hire keeps the rate of its day, also for a bike that comes by a swap', (t) => {
  const { shop, at } = newShop(t);
  const hire = shop.lend(1, only('T-01', 'child-seat'), '2026-06-01T18:00:00Z');
  shop.setRate('town', 1500, 400);
  shop.swap(hire, 'T-01', 'E-01', 4, 'flat tyre');
  assert.equal(shop.bike('T-01').place, 'workshop');
  assert.equal(shop.bike('E-01').hire, hire);
  assert.equal(shop.extras()[0].free, 2);
  at('2026-06-01T17:00');
  shop.giveBack(hire, 'E-01', 30);
  assert.equal(shop.customer(1).owes, 1200);
  assert.equal(shop.extras()[0].free, 3);
});

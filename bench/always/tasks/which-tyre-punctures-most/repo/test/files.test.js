import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readBikes, readHires, readTyres, readWorkshop } from '../src/files.js';

test('every bike and every tyre is known', () => {
  const bikes = new Set(readBikes().map((one) => one.bike));
  const tyres = new Set(readTyres().map((one) => one.code));
  for (const one of [...readHires(), ...readWorkshop()]) assert.ok(bikes.has(one.bike), one.bike);
  for (const one of readBikes()) assert.ok(tyres.has(one.front) && tyres.has(one.rear), one.bike);
  for (const one of readWorkshop()) assert.equal(tyres.has(one.tyre), one.what === 'fitted');
});

test('numbers are numbers', () => {
  for (const one of readHires()) assert.ok(one.km_out < 10_000 && one.km_back < 10_000);
  assert.equal(typeof readWorkshop()[0].km, 'number');
});

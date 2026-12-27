import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Roster } from '../lookout/roster.js';
import { duty, on7December } from './helpers.js';

const roster = new Roster(duty);

test('the day is from six to ten', () => {
  assert.equal(roster.onDuty(on7December('05:59:59')), 'night-1');
  assert.equal(roster.onDuty(on7December('06:00:00')), 'day-1');
  assert.equal(roster.onDuty(on7December('21:59:59')), 'day-1');
  assert.equal(roster.onDuty(on7December('22:00:00')), 'night-1');
});

test('a date goes before the day of the week', () => {
  assert.equal(roster.onDuty(Date.parse('2026-12-24T12:00:00+01:00')), 'eve');
});

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Calls } from '../lookout/calls.js';
import { Roster } from '../lookout/roster.js';
import { duty, on7December } from './helpers.js';

const since = on7December('21:58:00');
const at = (time) => ({ at: on7December(time), since });

test('the head is called from the second reminder on', () => {
  const calls = new Calls(new Roster(duty));
  assert.deepEqual(calls.for({ type: 'silence', ...at('21:58:15') }).to, ['day-1']);
  assert.deepEqual(calls.for({ type: 'still', ...at('22:00:15') }).to, ['night-1']);
  assert.deepEqual(calls.for({ type: 'still', ...at('22:02:15') }).to, ['night-1', 'head']);
});

test('whoever was called hears of the end', () => {
  const calls = new Calls(new Roster(duty));
  calls.for({ type: 'silence', ...at('21:58:15') });
  calls.for({ type: 'still', ...at('22:00:15') });
  assert.deepEqual(calls.for({ type: 'sound', ...at('22:01:00'), lasted: 180_000 }).to, ['day-1', 'night-1']);
  assert.deepEqual(calls.for({ type: 'silence', ...at('22:30:00') }).to, ['night-1']);
});

test('a message has the time of the station', () => {
  const calls = new Calls(new Roster(duty));
  assert.match(calls.for({ type: 'silence', ...at('21:58:15') }).text, /21:58:00/);
});

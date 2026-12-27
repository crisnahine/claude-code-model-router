import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clips, command } from '../lookout/clips.js';
import { on7December } from './helpers.js';

const silence = { since: on7December('10:20:00'), at: on7December('10:20:15'), type: 'silence' };
const sound = { since: on7December('10:20:00'), at: on7December('10:25:00'), type: 'sound', lasted: 300_000 };

test('ten minutes before and ten after', () => {
  assert.deepEqual(clips([silence, sound]), [{ from: on7December('10:10:00'), to: on7December('10:35:00') }]);
});

test('a silence that goes on has no clip', () => {
  assert.deepEqual(clips([silence]), []);
});

test('the command has times in UTC', () => {
  assert.match(command(clips([sound])[0]), /--from 2026-12-07T09:10:00.000Z --to 2026-12-07T09:35:00.000Z/);
});

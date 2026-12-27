import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createBus } from '../src/bus.js';

test('listeners hear their events', () => {
  const heard = [];
  const bus = createBus();
  bus.on('bike.ready', 'a.one', ({ bike }) => heard.push(bike));
  bus.emit('bike.ready', { bike: 'S-01' });
  bus.emit('bike.damaged', { bike: 'S-02' });
  assert.deepEqual(heard, ['S-01']);
});

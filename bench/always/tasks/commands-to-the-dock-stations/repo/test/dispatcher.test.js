import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createDispatcher } from '../src/dispatcher.js';
import { fakeClock, fakeLink, quiet } from './helpers.js';

test('an answer goes to the one who asked', async () => {
  const link = fakeLink();
  const docks = createDispatcher({ link, clock: fakeClock(), lines: 4 });
  const first = docks.ask(1, { do: 'release', dock: 3 });
  const second = docks.ask(2, { do: 'state' });
  await quiet();
  assert.deepEqual(link.sent.map(({ station, command }) => [station, command.do]), [[1, 'release'], [2, 'state']]);
  link.sent[1].resolve({ docks: ['B-0001'] });
  link.sent[0].resolve({ bike: 'B-0412' });
  assert.deepEqual(await first, { bike: 'B-0412' });
  assert.deepEqual(await second, { docks: ['B-0001'] });
  await docks.close();
});

test('so does an error', async () => {
  const link = fakeLink();
  const docks = createDispatcher({ link, clock: fakeClock(), lines: 4 });
  const asked = docks.ask(1, { do: 'light', dock: 3, colour: 'red' });
  await quiet();
  link.sent[0].reject(Object.assign(new Error('no such dock'), { code: 'STATION' }));
  await assert.rejects(asked, /no such dock/);
  await docks.close();
});

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { PART, makeFiles } from '../gantry/files.js';
import { runNight } from '../gantry/night.js';
import { FakeBox, FakeClock, FakeStore } from './helpers.js';

function night(sounds) {
  const box = new FakeBox();
  const clock = new FakeClock();
  const pool = new EncoderPool({ box, clock, sessions: 4, forLive: 1, patience: 20_000, idle: 120_000 });
  return { box, clock, pool, store: new FakeStore(sounds) };
}

test('a recording gets its three files', async () => {
  const { pool, store } = night({ 'a-1': 'sound' });
  await makeFiles('a-1', { pool, store });
  assert.deepEqual([...store.files], [['a-1.mp3', 'mp3:sound'], ['a-1.opus', 'opus:sound'], ['a-1.aac', 'aac:sound']]);
});

test('a long recording is encoded in parts', async () => {
  const { box, pool, store } = night({ 'a-1': 'x'.repeat(PART + 1) });
  await makeFiles('a-1', { pool, store });
  assert.deepEqual(box.sessions.map(({ encoded }) => encoded), [2, 2, 2]);
  assert.equal(store.files.get('a-1.aac').length, PART + 1 + 2 * 'aac:'.length);
});

test('a recording that fails has no files, and the others go on', async () => {
  const { box, clock, pool, store } = night({ '2026-12-07-news': 'good', '2026-12-07-quiz': 'bad', '2026-12-08-news': 'good' });
  box.onEncode = (_, bytes, format) => { if (String(bytes) === 'bad' && format === 'opus') throw new Error('the box says: no sound'); };
  const lines = [];
  const result = await runNight('2026-12-07', { pool, store, clock, say: (line) => lines.push(line) });
  assert.deepEqual(result, { made: ['2026-12-07-news'], failed: [{ id: '2026-12-07-quiz', reason: 'the box says: no sound' }] });
  assert.deepEqual([...store.files.keys()].sort(), ['2026-12-07-news.aac', '2026-12-07-news.mp3', '2026-12-07-news.opus']);
  assert.equal(lines.length, 2);
});

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { FakeBox } from './helpers.js';

// These are for the stopgap and go with it.

test('a session that was given back is used again', async () => {
  const box = new FakeBox();
  const pool = new EncoderPool({ box });
  const session = await pool.borrow();
  pool.giveBack(session);
  assert.equal(await pool.borrow(), session);
  assert.equal(box.sessions.length, 1);
});

test('a session that has failed is closed', async () => {
  const box = new FakeBox();
  const pool = new EncoderPool({ box });
  pool.drop(await pool.borrow());
  assert.equal(box.left.length, 0);
});

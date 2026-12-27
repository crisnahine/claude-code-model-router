import assert from 'node:assert/strict';
import { test } from 'node:test';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { carry } from '../gantry/relay.js';
import { FakeBox, FakeClock, FakePartner, FakeProgramme, settled } from './helpers.js';

function studio() {
  const box = new FakeBox();
  const clock = new FakeClock();
  const pool = new EncoderPool({ box, clock, sessions: 4, forLive: 1, patience: 20_000, idle: 120_000 });
  return { box, clock, pool, programme: new FakeProgramme('late-crates'), partner: new FakePartner('mp3') };
}

test('every block reaches the partner in its format', async () => {
  const { pool, programme, partner } = studio();
  programme.play('one', 'two');
  programme.end();
  await carry(programme, { pool, partner });
  assert.deepEqual(partner.got, ['mp3:one', 'mp3:two']);
});

test('a block whose session fails is encoded by another one', async () => {
  const { box, pool, programme, partner } = studio();
  box.onEncode = ({ id }) => { if (id < 3) throw new Error('the box says: worn out'); };
  programme.play('one', 'two');
  programme.end();
  await carry(programme, { pool, partner });
  assert.deepEqual(partner.got, ['mp3:one', 'mp3:two']);
  assert.equal(box.sessions.length, 3);
});

test('a block that fails three times ends the relay', async () => {
  const { box, pool, programme, partner } = studio();
  box.onEncode = () => { throw new Error('the box says: no sound'); };
  programme.play('one');
  programme.end();
  await assert.rejects(carry(programme, { pool, partner }), /no sound/);
  assert.equal(box.sessions.length, 3);
});

test('a relay that is stopped ends without an error', async () => {
  const { pool, programme, partner } = studio();
  const stopper = new AbortController();
  const relay = carry(programme, { pool, partner, signal: stopper.signal });
  programme.play('one');
  await settled();
  stopper.abort();
  await relay;
  assert.deepEqual(partner.got, ['mp3:one']);
});

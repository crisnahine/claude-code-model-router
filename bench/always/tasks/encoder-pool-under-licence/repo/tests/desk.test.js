import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Desk } from '../gantry/desk.js';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { FakeBox, FakeClock, FakePartner, FakeProgramme, settled } from './helpers.js';

function desk() {
  const partners = { fairholt: new FakePartner('mp3'), highmoor: new FakePartner('aac') };
  const pool = new EncoderPool({ box: new FakeBox(), clock: new FakeClock(), sessions: 4, forLive: 1, patience: 20_000, idle: 120_000 });
  return { partners, desk: new Desk({ pool, partners }) };
}

test('a relay is on air until it is stopped', async () => {
  const { desk: it, partners } = desk();
  const programme = new FakeProgramme('late-crates');
  it.start(programme, 'fairholt');
  programme.play('one');
  await settled();
  assert.deepEqual(it.onAir(), ['late-crates > fairholt']);
  await it.stop(programme, 'fairholt');
  assert.deepEqual(it.onAir(), []);
  assert.deepEqual(it.failed(), []);
  assert.deepEqual(partners.fairholt.got, ['mp3:one']);
});

test('a relay that fails is on the list', async () => {
  const { desk: it, partners } = desk();
  partners.highmoor.gone = true;
  const programme = new FakeProgramme('late-crates');
  it.start(programme, 'highmoor');
  programme.play('one');
  await settled();
  assert.deepEqual(it.onAir(), []);
  assert.deepEqual(it.failed(), [{ relay: 'late-crates > highmoor', reason: 'the partner has gone' }]);
});

test('there is no relay to somebody unknown', () => {
  assert.throws(() => desk().desk.start(new FakeProgramme('late-crates'), 'nobody'), RangeError);
});

import assert from 'node:assert/strict';
import { beforeEach, describe, test } from 'node:test';
import { OfficeError, OutboxClosed, OutboxFull } from '../lib/errors.js';
import { Outbox } from '../lib/outbox.js';
import { settle, TestClock, TestOffice } from './helpers.js';

let clock;
let office;
let outbox;

function open(options) {
  clock = new TestClock();
  office = new TestOffice();
  outbox = new Outbox({ send: office.send, clock, ...options });
}

/** The n-th reading: of its own buoy, all at the same time. */
const reading = (n, wave = n / 10) => ({ buoy: `KB${n}`, time: '2026-12-03T04:10:00Z', wave });
const from = (first, count) => Array.from({ length: count }, (_, n) => reading(first + n));

/** Adds a reading and keeps what becomes of its promise: undefined, `{ value }` or `{ error }`. */
function add(one) {
  const seen = { now: undefined };
  outbox.add(one).then((value) => { seen.now = { value }; }, (error) => { seen.now = { error }; });
  return seen;
}

function follow(promise) {
  const seen = { now: 'open' };
  promise.then(() => { seen.now = 'fulfilled'; }, () => { seen.now = 'rejected'; });
  return seen;
}

/** The requests so far, as `id: numbers of the buoys`. */
const sent = () => office.requests.map(({ batch }) => `${batch.id}: ${batch.readings.map(({ buoy }) => buoy.slice(2)).join(' ')}`);
const numbers = (first, last) => Array.from({ length: last - first + 1 }, (_, n) => first + n).join(' ');

async function accept(receipt = 'fine') {
  office.last.accept(receipt);
  await settle();
}

async function refuse(options) {
  const error = new OfficeError('no', options);
  office.last.refuse(error);
  await settle();
  return error;
}

beforeEach(() => open());

describe('batches', () => {
  test('a batch goes when the oldest has waited for 5 seconds', async () => {
    const first = add(reading(1));
    await clock.advance(3000);
    const second = add(reading(2));
    await clock.advance(1999);
    assert.deepEqual(sent(), []);
    assert.equal(outbox.waiting, 2);
    await clock.advance(1);
    assert.deepEqual(sent(), ['1: 1 2']);
    assert.deepEqual(office.last.batch.readings, [reading(1), reading(2)]);
    assert.equal(outbox.waiting, 0);
    assert.deepEqual([first.now, second.now], [undefined, undefined]);
    await accept('r-1');
    assert.deepEqual([first.now, second.now], [{ value: 'r-1' }, { value: 'r-1' }]);
  });

  test('a batch goes when there are 20', async () => {
    from(1, 19).forEach(add);
    await settle();
    assert.deepEqual(sent(), []);
    add(reading(20));
    await settle();
    assert.deepEqual(sent(), [`1: ${numbers(1, 20)}`]);
  });

  test('size and wait can be given', async () => {
    open({ size: 3, wait: 700 });
    from(1, 3).forEach(add);
    await settle();
    assert.deepEqual(sent(), ['1: 1 2 3']);
    await accept();
    add(reading(4));
    await clock.advance(699);
    assert.equal(office.requests.length, 1);
    await clock.advance(1);
    assert.deepEqual(sent(), ['1: 1 2 3', '2: 4']);
  });

  test('one batch at a time, and the next one at once when there are enough', async () => {
    open({ size: 3 });
    const all = from(1, 10).map(add);
    await clock.advance(60_000);
    assert.deepEqual(sent(), ['1: 1 2 3']);
    assert.equal(outbox.waiting, 7);
    await accept('one');
    assert.deepEqual(sent(), ['1: 1 2 3', '2: 4 5 6']);
    assert.deepEqual(all.slice(0, 4).map(({ now }) => now?.value), ['one', 'one', 'one', undefined]);
    await accept('two');
    await accept('three');
    assert.deepEqual(sent().slice(2), ['3: 7 8 9', '4: 10']);
    await accept('four');
    assert.deepEqual(all.map(({ now }) => now.value), ['one', 'one', 'one', 'two', 'two', 'two', 'three', 'three', 'three', 'four']);
  });

  test('enough of them go at once after an answer, though none has waited long', async () => {
    open({ size: 2 });
    from(1, 5).forEach(add);
    await settle();
    await accept();
    assert.deepEqual(sent(), ['1: 1 2', '2: 3 4']);
    await accept();
    assert.equal(office.requests.length, 2);
    await clock.advance(4999);
    assert.equal(office.requests.length, 2);
    await clock.advance(1);
    assert.deepEqual(sent()[2], '3: 5');
  });

  test('time runs while another batch is on its way', async () => {
    add(reading(1));
    await clock.advance(5000);
    add(reading(2));
    await clock.advance(2000);
    add(reading(3));
    await clock.advance(1000);
    await accept();
    await clock.advance(1999);
    assert.equal(office.requests.length, 1);
    await clock.advance(1);
    assert.deepEqual(sent(), ['1: 1', '2: 2 3']);
    add(reading(4));
    await clock.advance(5001);
    assert.equal(office.requests.length, 2);
    await accept();
    assert.deepEqual(sent()[2], '3: 4');
  });
});

describe('the same reading again', () => {
  test('the new one takes the place of the one that waits', async () => {
    open({ size: 3 });
    const old = add(reading(1, 1));
    await clock.advance(3000);
    add(reading(2));
    const corrected = add(reading(1, 9));
    await settle();
    assert.equal(outbox.waiting, 2);
    await clock.advance(1999);
    assert.deepEqual(sent(), []);
    await clock.advance(1);
    assert.deepEqual(office.last.batch.readings, [reading(1, 9), reading(2)]);
    await accept('r');
    assert.deepEqual([old.now, corrected.now], [{ value: 'r' }, { value: 'r' }]);
  });

  test('the same buoy at another time, and another buoy at the same time, are other readings', async () => {
    const three = [reading(1), { ...reading(1), time: '2026-12-03T04:20:00Z' }, reading(2)];
    three.forEach(add);
    assert.equal(outbox.waiting, 3);
    await clock.advance(5000);
    assert.deepEqual(office.last.batch.readings, three);
  });

  test('a batch on its way stays as it is', async () => {
    const old = add(reading(1, 1));
    await clock.advance(5000);
    const corrected = add(reading(1, 9));
    await settle();
    assert.equal(outbox.waiting, 1);
    await refuse();
    await clock.advance(1000);
    assert.deepEqual(office.last.batch.readings, [reading(1, 1)]);
    await accept('first');
    assert.deepEqual([old.now, corrected.now], [{ value: 'first' }, undefined]);
    await clock.advance(5000);
    assert.deepEqual(office.last.batch.readings, [reading(1, 9)]);
    await accept('second');
    assert.deepEqual(corrected.now, { value: 'second' });
  });

  test('a correction during a pause waits for the next batch', async () => {
    add(reading(1, 1));
    await clock.advance(5000);
    await refuse();
    add(reading(1, 9));
    await clock.advance(1000);
    assert.deepEqual(office.last.batch.readings, [reading(1, 1)]);
    assert.equal(outbox.waiting, 1);
  });
});

describe('when a request fails', () => {
  test('the same batch goes again after 1, 2 and 4 seconds, and is given up after that', async () => {
    const one = add(reading(1));
    await clock.advance(5000);
    for (const pause of [1000, 2000, 4000]) {
      await refuse();
      const before = office.requests.length;
      await clock.advance(pause - 1);
      assert.equal(office.requests.length, before);
      await clock.advance(1);
      assert.equal(office.requests.length, before + 1);
    }
    assert.deepEqual(sent(), ['1: 1', '1: 1', '1: 1', '1: 1']);
    assert.equal(one.now, undefined);
    const last = await refuse();
    assert.equal(one.now.error, last);
    await clock.advance(100_000);
    assert.equal(office.requests.length, 4);
  });

  test('tries and pause can be given', async () => {
    open({ tries: 2, pause: 50 });
    const one = add(reading(1));
    await clock.advance(5000);
    await refuse();
    await clock.advance(49);
    assert.equal(office.requests.length, 1);
    await clock.advance(1);
    assert.equal(office.requests.length, 2);
    const error = await refuse();
    assert.equal(one.now.error, error);
  });

  test('nothing else is sent in the meantime, and nothing gets into the batch', async () => {
    open({ size: 2 });
    from(1, 2).forEach(add);
    await settle();
    await refuse();
    const later = from(3, 3).map(add);
    await clock.advance(999);
    assert.deepEqual(sent(), ['1: 1 2']);
    assert.equal(outbox.waiting, 3);
    await clock.advance(1);
    assert.deepEqual(sent(), ['1: 1 2', '1: 1 2']);
    await accept();
    assert.deepEqual(sent()[2], '2: 3 4');
    await accept('later');
    assert.deepEqual(later.map(({ now }) => now?.value), ['later', 'later', undefined]);
  });

  test('retryAfter stands in for one pause', async () => {
    add(reading(1));
    await clock.advance(5000);
    await refuse({ retryAfter: 7000 });
    await clock.advance(6999);
    assert.equal(office.requests.length, 1);
    await clock.advance(1);
    assert.equal(office.requests.length, 2);
    await refuse();
    await clock.advance(1999);
    assert.equal(office.requests.length, 2);
    await clock.advance(1);
    assert.equal(office.requests.length, 3);
    await refuse({ retryAfter: 0 });
    await clock.advance(0);
    assert.equal(office.requests.length, 4);
  });

  test('a final error ends it at once, and the next batch goes', async () => {
    open({ size: 2 });
    const all = from(1, 4).map(add);
    await settle();
    const error = await refuse({ final: true });
    assert.deepEqual(all.map(({ now }) => now?.error), [error, error, undefined, undefined]);
    assert.deepEqual(sent(), ['1: 1 2', '2: 3 4']);
    await accept('fine');
    assert.deepEqual(all[3].now, { value: 'fine' });
  });

  test('a send that throws is one that fails', async () => {
    let count = 0;
    clock = new TestClock();
    outbox = new Outbox({
      clock,
      send: () => {
        count += 1;
        if (count === 1) throw new Error('broken');
        return Promise.resolve('fine');
      },
    });
    const one = add(reading(1));
    await clock.advance(5999);
    assert.equal(count, 1);
    await clock.advance(1);
    assert.deepEqual([count, one.now], [2, { value: 'fine' }]);
  });

  test('all promises of a reading that was corrected are rejected', async () => {
    const both = [add(reading(1, 1)), add(reading(1, 2))];
    await clock.advance(5000);
    const error = await refuse({ final: true });
    assert.deepEqual(both.map(({ now }) => now.error), [error, error]);
  });
});

describe('room', () => {
  test('200 may wait, and those on their way do not count', async () => {
    from(1, 20).forEach(add);
    await settle();
    const all = from(21, 200).map(add);
    await settle();
    assert.equal(outbox.waiting, 200);
    assert.ok(all.every(({ now }) => now === undefined));
    const over = add(reading(500));
    const corrected = add(reading(21, 77));
    await settle();
    assert.ok(over.now.error instanceof OutboxFull);
    assert.equal(corrected.now, undefined);
    assert.equal(outbox.waiting, 200);
    await accept();
    assert.deepEqual(office.last.batch.readings, [reading(21, 77), ...from(22, 19)]);
    const again = add(reading(500));
    await settle();
    assert.equal(again.now, undefined);
    assert.equal(outbox.waiting, 181);
  });

  test('room can be given', async () => {
    open({ room: 2 });
    const all = from(1, 3).map(add);
    await settle();
    assert.deepEqual(all.map(({ now }) => now?.error instanceof OutboxFull), [false, false, true]);
    await clock.advance(5000);
    assert.deepEqual(sent(), ['1: 1 2']);
  });
});

describe('flush', () => {
  test('it sends all that waits, batch after batch', async () => {
    open({ size: 2 });
    from(1, 5).forEach(add);
    await settle();
    const flush = follow(outbox.flush());
    await settle();
    assert.deepEqual(sent(), ['1: 1 2']);
    await accept();
    await accept();
    assert.deepEqual(sent(), ['1: 1 2', '2: 3 4', '3: 5']);
    assert.equal(flush.now, 'open');
    await accept();
    assert.equal(flush.now, 'fulfilled');
    add(reading(6));
    await clock.advance(4999);
    assert.equal(office.requests.length, 3);
    await clock.advance(1);
    assert.deepEqual(sent()[3], '4: 6');
  });

  test('it waits for what is on its way', async () => {
    add(reading(1));
    await clock.advance(5000);
    const flush = follow(outbox.flush());
    await settle();
    assert.equal(flush.now, 'open');
    await accept();
    assert.equal(flush.now, 'fulfilled');
  });

  test('it has nothing to do', async () => {
    const flush = follow(outbox.flush());
    await settle();
    assert.equal(flush.now, 'fulfilled');
    assert.deepEqual(sent(), []);
    add(reading(1));
    await clock.advance(4999);
    assert.deepEqual(sent(), []);
  });

  test('it does not mind a batch that is given up, and does not cut a pause short', async () => {
    open({ size: 2, tries: 2 });
    from(1, 3).forEach(add);
    await settle();
    await refuse();
    const flush = follow(outbox.flush());
    await clock.advance(999);
    assert.deepEqual(sent(), ['1: 1 2']);
    await clock.advance(1);
    await refuse();
    assert.deepEqual(sent(), ['1: 1 2', '1: 1 2', '2: 3']);
    await refuse({ final: true });
    assert.equal(flush.now, 'fulfilled');
  });

  test('it does not wait for what comes later', async () => {
    add(reading(1));
    const flush = follow(outbox.flush());
    await settle();
    const later = add(reading(2));
    await settle();
    await accept();
    assert.equal(flush.now, 'fulfilled');
    assert.equal(later.now, undefined);
    await clock.advance(5000);
    assert.deepEqual(sent(), ['1: 1', '2: 2']);
  });
});

describe('close', () => {
  test('it sends what waits, takes nothing more and leaves no timer', async () => {
    const one = add(reading(1));
    await clock.advance(5000);
    const two = add(reading(2));
    const close = follow(outbox.close());
    const late = [add(reading(3)), add(reading(2, 9))];
    await settle();
    assert.ok(late.every(({ now }) => now.error instanceof OutboxClosed));
    assert.equal(close.now, 'open');
    await accept('one');
    assert.deepEqual(office.last.batch.readings, [reading(2)]);
    assert.equal(close.now, 'open');
    await refuse();
    await clock.advance(1000);
    await accept('two');
    assert.deepEqual([one.now, two.now, close.now], [{ value: 'one' }, { value: 'two' }, 'fulfilled']);
    assert.equal(clock.timers, 0);
    await clock.advance(100_000);
    assert.equal(office.requests.length, 3);
  });

  test('it leaves no timer when the wait had begun', async () => {
    add(reading(1));
    await clock.advance(100);
    const close = follow(outbox.close());
    await settle();
    await accept();
    assert.equal(close.now, 'fulfilled');
    assert.equal(clock.timers, 0);
  });

  test('it may be called again', async () => {
    add(reading(1));
    const all = [follow(outbox.close()), follow(outbox.close())];
    await settle();
    assert.deepEqual(all.map(({ now }) => now), ['open', 'open']);
    await accept();
    all.push(follow(outbox.close()));
    await settle();
    assert.deepEqual(all.map(({ now }) => now), ['fulfilled', 'fulfilled', 'fulfilled']);
    const late = add(reading(2));
    await settle();
    assert.ok(late.now.error instanceof OutboxClosed);
    assert.equal(outbox.waiting, 0);
  });
});

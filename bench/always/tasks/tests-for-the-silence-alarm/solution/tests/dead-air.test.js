import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DeadAirWatch } from '../lookout/dead-air.js';

const QUIET = -60;
const SOUND = -20;

/** Only what docs/dead-air.md names. An event may have more in it. */
function named({ type, at, since, lasted }) {
  return type === 'sound' ? { type, at, since, lasted } : { type, at, since };
}

/** Hands in the readings, `[at, db]`, and gives all events. */
function told(options, ...readings) {
  const watch = new DeadAirWatch(options);
  return readings.flatMap(([at, db]) => watch.level(at, db)).map(named);
}

/** A reading a second from `from` until `to`, both included. */
function every(from, to, db) {
  const readings = [];
  for (let at = from; at <= to; at += 1_000) readings.push([at, db]);
  return readings;
}

const silence = (at, since) => ({ type: 'silence', at, since });
const still = (at, since) => ({ type: 'still', at, since });
const sound = (at, since, lasted) => ({ type: 'sound', at, since, lasted });

// Quiet and sound

test('quiet is below the level, not at it', () => {
  assert.deepEqual(told({}, ...every(0, 30_000, -48)), []);
  assert.deepEqual(told({}, ...every(0, 20_000, -48.1)), [silence(15_000, 0)]);
  assert.deepEqual(told({ quiet: -30 }, ...every(0, 30_000, -30)), []);
  assert.deepEqual(told({ quiet: -30 }, ...every(0, 20_000, -31)), [silence(15_000, 0)]);
});

test('a dead line is a reading like any other', () => {
  assert.deepEqual(told({}, ...every(0, 20_000, -Infinity)), [silence(15_000, 0)]);
});

test('the silence begins with the first quiet reading, whatever time that has', () => {
  assert.deepEqual(told({}, [100_000, SOUND], [102_000, QUIET], [106_000, QUIET], [120_000, QUIET]), [silence(117_000, 102_000)]);
  assert.deepEqual(told({}, ...every(500_000, 520_000, QUIET)), [silence(515_000, 500_000)]);
});

// The alarm

test('exactly `after` is enough, and less is not', () => {
  assert.deepEqual(told({}, ...every(0, 14_000, QUIET), [14_999, SOUND], ...every(16_000, 30_000, SOUND)), []);
  assert.deepEqual(told({}, ...every(0, 14_000, QUIET), [15_000, SOUND]), [silence(15_000, 0)]);
  assert.deepEqual(told({ after: 4_000 }, [0, QUIET], [3_999, QUIET]), []);
  assert.deepEqual(told({ after: 4_000 }, [0, QUIET], [4_000, QUIET]), [silence(4_000, 0)]);
});

test('a call returns what happened up to its time, and once', () => {
  const watch = new DeadAirWatch();
  assert.deepEqual(watch.level(0, QUIET), []);
  assert.deepEqual(watch.level(14_999, QUIET), []);
  assert.deepEqual(watch.level(17_300, QUIET).map(named), [silence(15_000, 0)]);
  assert.deepEqual(watch.level(18_000, QUIET), []);
});

// The end of a silence and crackles

test('exactly `clear` ends a silence, from the moment at which the sound began', () => {
  const watch = new DeadAirWatch();
  for (const [at, db] of [...every(0, 20_000, QUIET), [21_000, SOUND], [22_000, SOUND]]) watch.level(at, db);
  assert.deepEqual(watch.level(23_999, SOUND), []);
  assert.deepEqual(watch.level(24_000, SOUND).map(named), [sound(21_000, 0, 21_000)]);
});

test('the end is told with the time of the sound, however late the next reading is', () => {
  assert.deepEqual(told({}, ...every(0, 20_000, QUIET), [21_000, SOUND], [25_500, SOUND]), [silence(15_000, 0), sound(21_000, 0, 21_000)]);
});

test('`clear` can be another', () => {
  const readings = [...every(0, 20_000, QUIET), [21_000, SOUND], [22_000, QUIET]];
  assert.deepEqual(told({ clear: 1_000 }, ...readings), [silence(15_000, 0), sound(21_000, 0, 21_000)]);
  assert.deepEqual(told({ clear: 1_001 }, ...readings), [silence(15_000, 0)]);
});

test('a crackle before the alarm changes nothing', () => {
  assert.deepEqual(told({}, ...every(0, 5_000, QUIET), [6_000, SOUND], [8_999, QUIET], ...every(9_000, 20_000, QUIET)), [silence(15_000, 0)]);
});

test('a crackle after the alarm changes nothing', () => {
  const crackle = [[20_000, SOUND], [22_999, QUIET], ...every(23_000, 40_000, QUIET)];
  assert.deepEqual(told({}, ...every(0, 19_000, QUIET), ...crackle), [silence(15_000, 0)]);
});

test('the times of crackles do not add up', () => {
  const crackling = [];
  for (let at = 16_000; at < 40_000; at += 4_000) crackling.push([at, SOUND], [at + 2_500, QUIET]);
  assert.deepEqual(told({}, ...every(0, 15_000, QUIET), ...crackling, [41_000, QUIET]), [silence(15_000, 0)]);
});

test('nobody hears of a silence that is over before the alarm', () => {
  assert.deepEqual(told({}, ...every(0, 10_000, QUIET), ...every(11_000, 40_000, SOUND)), []);
});

test('there is no alarm during a crackle, but as soon as it is over', () => {
  const watch = new DeadAirWatch();
  for (const [at, db] of [...every(0, 13_000, QUIET), [14_000, SOUND], [15_500, SOUND]]) assert.deepEqual(watch.level(at, db), []);
  watch.level(16_200, QUIET);
  assert.deepEqual(watch.level(17_000, QUIET).map(named), [silence(16_200, 0)]);
});

test('sound that stays when the alarm is due means that there is none', () => {
  assert.deepEqual(told({}, ...every(0, 13_000, QUIET), ...every(14_000, 40_000, SOUND)), []);
});

test('after a silence the next one has times of its own', () => {
  assert.deepEqual(told({ remind: 10_000 }, ...every(0, 20_000, QUIET), ...every(21_000, 30_000, SOUND), ...every(31_000, 57_000, QUIET)), [
    silence(15_000, 0), sound(21_000, 0, 21_000), silence(46_000, 31_000), still(56_000, 31_000),
  ]);
});

test('a short silence leaves nothing for the next one', () => {
  assert.deepEqual(told({}, ...every(0, 10_000, QUIET), ...every(11_000, 14_000, SOUND), ...every(15_000, 31_000, QUIET)), [silence(30_000, 15_000)]);
});

// Reminders

test('there is a reminder every two minutes', () => {
  const readings = every(0, 375_000, QUIET);
  assert.deepEqual(told({}, ...readings), [silence(15_000, 0), still(135_000, 0), still(255_000, 0), still(375_000, 0)]);
  assert.deepEqual(told({}, ...every(0, 134_999, QUIET), [134_999, QUIET]), [silence(15_000, 0)]);
});

test('one call can bring several', () => {
  const watch = new DeadAirWatch({ remind: 5_000 });
  watch.level(0, QUIET);
  assert.deepEqual(watch.level(27_000, QUIET).map(named), [silence(15_000, 0), still(20_000, 0), still(25_000, 0)]);
  assert.deepEqual(watch.level(30_000, QUIET).map(named), [still(30_000, 0)]);
});

test('no reminders with 0', () => {
  assert.deepEqual(told({ remind: 0 }, ...every(0, 400_000, QUIET)), [silence(15_000, 0)]);
});

test('reminders count from the alarm, also from one that was late', () => {
  assert.deepEqual(told({ remind: 10_000 }, ...every(0, 13_000, QUIET), [14_000, SOUND], ...every(16_000, 37_000, QUIET)), [
    silence(16_000, 0), still(26_000, 0), still(36_000, 0),
  ]);
});

test('a reminder during a crackle is left out, and the next ones keep their times', () => {
  assert.deepEqual(told({ remind: 10_000 }, ...every(0, 23_000, QUIET), [24_000, SOUND], ...every(26_000, 47_000, QUIET)), [
    silence(15_000, 0), still(35_000, 0), still(45_000, 0),
  ]);
});

test('there is no reminder once the sound is back', () => {
  assert.deepEqual(told({ remind: 10_000 }, ...every(0, 23_000, QUIET), ...every(24_000, 60_000, SOUND)), [silence(15_000, 0), sound(24_000, 0, 24_000)]);
});

// Readings that stay away

test('a reading counts for `gap`, and from then on it is quiet', () => {
  assert.deepEqual(told({}, [0, SOUND], [19_999, SOUND]), []);
  assert.deepEqual(told({}, [0, SOUND], [20_000, SOUND]), [silence(20_000, 5_000)]);
  assert.deepEqual(told({ gap: 2_000 }, [0, SOUND], [17_000, SOUND]), [silence(17_000, 2_000)]);
});

test('sound that comes within `gap` has no hole', () => {
  assert.deepEqual(told({ after: 1_000 }, [0, SOUND], [5_000, SOUND], [10_000, SOUND]), []);
});

test('a silence goes on while no reading comes', () => {
  assert.deepEqual(told({}, [0, QUIET], [40_000, QUIET]), [silence(15_000, 0)]);
});

test('sound that is followed by nothing ends a silence and begins another', () => {
  assert.deepEqual(told({}, ...every(0, 20_000, QUIET), [21_000, SOUND], [60_000, SOUND]), [
    silence(15_000, 0), sound(21_000, 0, 21_000), silence(41_000, 26_000),
  ]);
});

// Planned silence

test('a planned silence counts as sound', () => {
  const planned = [{ from: 10_000, to: 70_000 }];
  assert.deepEqual(told({ planned }, ...every(0, 9_000, SOUND), ...every(10_000, 69_000, QUIET), ...every(70_000, 90_000, SOUND)), []);
});

test('if it is still quiet at the end of it, a silence begins there', () => {
  assert.deepEqual(told({ planned: [{ from: 10_000, to: 70_500 }] }, ...every(9_000, 90_000, QUIET)), [silence(85_500, 70_500)]);
});

test('a planned silence ends one that goes on, at the moment at which it begins', () => {
  assert.deepEqual(told({ planned: [{ from: 20_500, to: 50_000 }] }, ...every(0, 60_000, QUIET)), [silence(15_000, 0), sound(20_500, 0, 20_500)]);
});

test('a planned silence needs no readings', () => {
  assert.deepEqual(told({ planned: [{ from: 3_000, to: 50_000 }] }, [0, SOUND], [51_000, SOUND]), []);
});

test('there can be several', () => {
  const planned = [{ from: 1_000, to: 30_000 }, { from: 40_000, to: 80_000 }];
  assert.deepEqual(told({ planned }, [0, SOUND], ...every(1_000, 29_000, QUIET), ...every(30_000, 39_000, SOUND), ...every(40_000, 79_000, QUIET), [80_000, SOUND]), []);
});

// Readings that are wrong, or that come twice

test('of two readings with the same time the later call counts', () => {
  assert.deepEqual(told({}, [0, SOUND], [0, QUIET], ...every(1_000, 15_000, QUIET)), [silence(15_000, 0)]);
  assert.deepEqual(told({}, [0, QUIET], [0, SOUND], ...every(1_000, 15_000, SOUND)), []);
});

test('a reading that is too early is refused and not taken', () => {
  for (const early of [9_999, 2_000]) {
    const watch = new DeadAirWatch({ gap: 60_000 });
    watch.level(10_000, SOUND);
    watch.level(10_000, QUIET);
    assert.throws(() => watch.level(early, SOUND), RangeError);
    assert.deepEqual(watch.level(25_000, QUIET).map(named), [silence(25_000, 10_000)]);
  }
});

test('what is no level is refused and not taken', () => {
  const watch = new DeadAirWatch();
  watch.level(0, QUIET);
  for (const db of [NaN, undefined, null, '-20']) assert.throws(() => watch.level(12_000, db), TypeError, String(db));
  assert.deepEqual(watch.level(11_000, QUIET), []);
  assert.deepEqual(watch.level(15_000, QUIET).map(named), [silence(15_000, 0)]);
});

// `alarm`

test('`alarm` is true from the one call to the other', () => {
  const watch = new DeadAirWatch();
  const seen = [];
  for (const [at, db] of [...every(0, 20_000, QUIET), ...every(21_000, 26_000, SOUND)]) {
    watch.level(at, db);
    seen.push(watch.alarm);
  }
  assert.equal(new DeadAirWatch().alarm, false);
  assert.deepEqual(seen, [...Array(15).fill(false), ...Array(9).fill(true), ...Array(3).fill(false)]);
});

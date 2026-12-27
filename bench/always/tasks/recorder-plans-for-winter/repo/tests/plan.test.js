import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { PlanError } from '../reelroom/errors.js';
import { readPlan } from '../reelroom/plan.js';

const settings = (text) => readPlan(text).map(({ format, keep, copies }) => `${format} ${keep} ${copies}`);

test('a job', () => {
  assert.deepEqual(readPlan('line N1\nsat,sun 23:30-01:00 last-dance keep=90d # to the end\n'), [
    { name: 'last-dance', line: 'N1', days: [5, 6], from: 1410, minutes: 90, format: 'opus96', keep: '90d', copies: '1', number: 2 },
  ]);
});

test('a whole day', () => {
  assert.equal(readPlan('line N1\ndaily 00:00-00:00 log')[0].minutes, 1440);
});

test('settings hold below, for the file or for the line', () => {
  assert.deepEqual(
    settings('set keep 60d\nline N1\nmon 01:00-02:00 a\nset format flac\nmon 01:00-02:00 b copies=2 keep=always\nline N2\nmon 01:00-02:00 c'),
    ['opus96 60d 1', 'flac always 2', 'opus96 60d 1']);
});

test('what is wrong is told with its line', () => {
  for (const [text, line] of [
    ['mon 01:00-02:00 a', 1],
    ['line N1\nmon 01:00 a', 2],
    ['line N1\nmon 01:00-02:00 a keep=2y', 2],
    ['line N1\n\nset volume 3', 3],
    ['line N1\nmon 01:00-02:00 a\nline N2\nmon-tue 01:30-02:30 a', 4],
  ]) {
    assert.throws(() => readPlan(text), (error) => error instanceof PlanError && error.line === line, text);
  }
});

test('the form of our own files is right', () => {
  const folder = new URL('../recorders/', import.meta.url);
  for (const file of readdirSync(folder)) assert.ok(readPlan(readFileSync(new URL(file, folder), 'utf8')).length, file);
});

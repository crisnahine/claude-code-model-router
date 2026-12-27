import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { SettingsError } from '../gantry/errors.js';
import { readSettings } from '../gantry/settings.js';

function settings(t, change) {
  const folder = mkdtempSync(join(tmpdir(), 'gantry-'));
  t.after(() => rmSync(folder, { recursive: true, force: true }));
  writeFileSync(join(folder, 'gantry.json'), JSON.stringify({ box: {}, folders: {}, partners: {}, ...change }));
  return () => readSettings(join(folder, 'gantry.json'));
}

test('what is left out has its default', (t) => {
  assert.deepEqual(settings(t, { encoders: { sessions: 6 } })().encoders, { sessions: 6, forLive: 1, patienceMs: 20_000, idleMs: 120_000 });
});

test('the night needs a session', (t) => {
  assert.throws(settings(t, { encoders: { sessions: 2, forLive: 2 } }), SettingsError);
});

test('an unknown setting is refused', (t) => {
  assert.throws(settings(t, { encoders: { session: 2 } }), SettingsError);
});

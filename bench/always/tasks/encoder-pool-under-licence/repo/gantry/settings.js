import { readFileSync } from 'node:fs';
import { SettingsError } from './errors.js';

const ENCODERS = { sessions: 4, forLive: 1, patienceMs: 20_000, idleMs: 120_000 };

export function readSettings(path) {
  const given = JSON.parse(readFileSync(path, 'utf8'));
  const encoders = { ...ENCODERS, ...given.encoders };
  for (const [key, value] of Object.entries(encoders)) {
    if (!(key in ENCODERS)) throw new SettingsError(`there is no setting encoders.${key}`);
    if (!Number.isInteger(value) || value < 0) throw new SettingsError(`encoders.${key} has to be a whole number`);
  }
  if (encoders.forLive >= encoders.sessions) throw new SettingsError('encoders.forLive leaves nothing for the night');
  for (const part of ['box', 'folders', 'partners']) if (!given[part]) throw new SettingsError(`${part} is missing`);
  return { ...given, encoders };
}

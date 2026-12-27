import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { main } from '../strongroom/cli.js';

/** A piece of sound that is cut into one chunk of its own: noise that `seed` decides, and a rest behind it. */
export function piece(seed, samples = 6_000, rest = 1_000) {
  const bytes = Buffer.alloc(samples + rest, 128);
  let state = (seed * 2_654_435_761) >>> 0 || 1;
  for (let at = 0; at < samples; at++) {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    bytes[at] = at % 2 ? 131 + ((state >>> 8) % 120) : (state >>> 8) % 126;
  }
  return bytes;
}

export const secondsOf = (sound) => String(sound.length / 8_000);

/** A vault in a folder of its own, and the commands with it. The test `t` removes it. */
export function vault(t, first = '2026-01-01') {
  const folder = mkdtempSync(join(tmpdir(), 'strongroom-'));
  t?.after(() => rmSync(folder, { recursive: true, force: true }));
  const place = join(folder, 'vault');
  let day = first;
  const run = (...argv) => {
    const lines = [];
    const errors = [];
    const code = main([...argv, '--vault', place, '--today', day], { out: (l) => lines.push(l), err: (l) => errors.push(l) });
    return { code, lines, errors };
  };
  const file = (sound) => {
    const path = join(folder, 'in.raw');
    writeFileSync(path, sound);
    return path;
  };
  run('init');
  return {
    place,
    run,
    file,
    on(next) {
      day = next;
      return this;
    },
    /** The sound of a recording, or the reason why there is none. */
    sound(id) {
      const path = join(folder, 'out.raw');
      const { code, errors } = run('export', id, path);
      return code ? errors[0] : readFileSync(path);
    },
    chunkFiles() {
      return readdirSync(join(place, 'chunks'), { recursive: true }).filter((name) => name.endsWith('.raw')).length;
    },
  };
}

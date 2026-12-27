import { createHash } from 'node:crypto';

/** docs/chunks.md has the reasons for these numbers. They can't change without every chunk being cut anew. */
export const REST = [126, 130];
export const QUIET = 800;
export const LEAST = 4_000;
export const MOST = 80_000;

export function nameOf(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

/** Cuts a sound into chunks, `{ name, size, bytes }`, that make up the sound again in this order. */
export function slice(sound) {
  const chunks = [];
  let start = 0;
  let quiet = 0;
  const cut = (end) => {
    const bytes = sound.subarray(start, end);
    chunks.push({ name: nameOf(bytes), size: bytes.length, bytes });
    start = end;
  };
  for (let at = 0; at < sound.length; at++) {
    const rests = sound[at] >= REST[0] && sound[at] <= REST[1];
    if (at - start === MOST || (!rests && quiet >= QUIET && at - start >= LEAST)) cut(at);
    quiet = rests ? quiet + 1 : 0;
  }
  if (start < sound.length) cut(sound.length);
  return chunks;
}

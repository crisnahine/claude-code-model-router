/** The files of one recording. docs/files.md has what it promises. */

export const FORMATS = ['mp3', 'opus', 'aac'];
export const PART = 256 * 1024;

async function encodeAll(sound, format, { pool, signal }) {
  const loan = await pool.borrow({ kind: 'archive', signal });
  let broken = false;
  try {
    const parts = [];
    for (let at = 0; at < sound.length; at += PART) {
      signal.throwIfAborted();
      broken = true;
      parts.push(await loan.session.encode(sound.subarray(at, at + PART), format));
      broken = false;
    }
    return Buffer.concat(parts);
  } finally {
    loan.giveBack({ broken });
  }
}

/** Makes the files of the recording `id` and writes them once all are there. If one can't be made, the other two stop. */
export async function makeFiles(id, { pool, store, signal }) {
  const sound = await store.sound(id);
  const failure = new AbortController();
  const stop = signal ? AbortSignal.any([signal, failure.signal]) : failure.signal;
  const files = await Promise.allSettled(FORMATS.map(async (format) => {
    try {
      return await encodeAll(sound, format, { pool, signal: stop });
    } catch (error) {
      failure.abort(error);
      throw error;
    }
  }));
  if (stop.aborted) throw stop.reason;
  for (const [n, format] of FORMATS.entries()) await store.write(`${id}.${format}`, files[n].value);
}

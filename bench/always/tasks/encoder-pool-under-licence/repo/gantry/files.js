/** The files of one recording. docs/files.md has what it promises. */

export const FORMATS = ['mp3', 'opus', 'aac'];
export const PART = 256 * 1024;

async function encodeAll(sound, format, pool) {
  const session = await pool.borrow();
  try {
    const parts = [];
    for (let at = 0; at < sound.length; at += PART) {
      parts.push(await session.encode(sound.subarray(at, at + PART), format));
    }
    pool.giveBack(session);
    return Buffer.concat(parts);
  } catch (error) {
    pool.drop(session);
    throw error;
  }
}

/** Makes the files of the recording `id` and writes them once all are there. */
export async function makeFiles(id, { pool, store }) {
  const sound = await store.sound(id);
  const files = await Promise.all(FORMATS.map((format) => encodeAll(sound, format, pool)));
  for (const [n, format] of FORMATS.entries()) await store.write(`${id}.${format}`, files[n]);
}

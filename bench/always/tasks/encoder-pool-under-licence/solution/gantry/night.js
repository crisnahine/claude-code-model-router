import { makeFiles } from './files.js';

/** Makes the files of all recordings of a day that have none yet. Gives `{ made, failed: [{ id, reason }] }`. */
export async function runNight(day, { pool, store, clock, signal, say = () => {} }) {
  const made = [];
  const failed = [];
  const ids = await store.recordings(day);
  await Promise.all(ids.map(async (id) => {
    const began = clock.now();
    try {
      await makeFiles(id, { pool, store, signal });
      made.push(id);
      say(`${id}: ${((clock.now() - began) / 1000).toFixed(1)} s`);
    } catch (error) {
      failed.push({ id, reason: error.message });
      say(`${id}: ${error.message}`);
    }
  }));
  return { made: made.sort(), failed: failed.sort((a, b) => (a.id < b.id ? -1 : 1)) };
}

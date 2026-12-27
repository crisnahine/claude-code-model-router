/** One programme on its way to one partner. docs/relays.md has what it promises. */

const TRIES = 3;

/**
 * Carries `programme` to `partner` until the programme ends or `signal` is aborted. `programme.blocks()` gives the sound block by block as
 * the studio makes it, and ends when `programme.stop()` is called.
 */
export async function carry(programme, { pool, partner, signal }) {
  const stop = () => programme.stop();
  signal?.addEventListener('abort', stop, { once: true });
  let session = null;
  try {
    for await (const block of programme.blocks()) {
      if (signal?.aborted) break;
      let encoded;
      for (let tries = 1; encoded === undefined; tries++) {
        session ??= await pool.borrow();
        try {
          encoded = await session.encode(block, partner.format);
        } catch (error) {
          pool.drop(session);
          session = null;
          if (tries === TRIES) throw error;
        }
      }
      await partner.send(encoded);
    }
  } finally {
    signal?.removeEventListener('abort', stop);
    if (session) pool.giveBack(session);
  }
}

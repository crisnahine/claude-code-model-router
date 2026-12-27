/** One programme on its way to one partner. docs/relays.md has what it promises. */

const TRIES = 3;

/**
 * Carries `programme` to `partner` until the programme ends or `signal` is aborted. `programme.blocks()` gives the sound block by block as
 * the studio makes it, and ends when `programme.stop()` is called.
 */
export async function carry(programme, { pool, partner, signal }) {
  const stop = () => programme.stop();
  signal?.addEventListener('abort', stop, { once: true });
  let loan = null;
  try {
    for await (const block of programme.blocks()) {
      if (signal?.aborted) break;
      let encoded;
      for (let tries = 1; encoded === undefined; tries++) {
        loan ??= await pool.borrow({ kind: 'live', signal });
        try {
          encoded = await loan.session.encode(block, partner.format);
        } catch (error) {
          loan.giveBack({ broken: true });
          loan = null;
          if (tries === TRIES) throw error;
        }
      }
      await partner.send(encoded);
    }
  } catch (error) {
    if (!signal?.aborted) throw error;
  } finally {
    signal?.removeEventListener('abort', stop);
    loan?.giveBack();
  }
}

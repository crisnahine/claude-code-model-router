import { daysBetween } from './days.js';

/** How long a chunk that nobody holds any more is still kept. docs/sweeping.md says why. */
export const GRACE = 14;

/** Deletes the chunks that nobody has held for GRACE days, and gives them as `{ name, size }`. */
export function sweep(vault) {
  const due = vault.ledger.free().filter(([, entry]) => daysBetween(entry.free_since, vault.day) >= GRACE);
  for (const [name] of due) {
    vault.ledger.forget(name);
    vault.chunks.remove(name);
  }
  vault.ledger.save();
  return due.map(([name, { size }]) => ({ name, size }));
}

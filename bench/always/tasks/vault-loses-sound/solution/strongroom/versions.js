import { each } from './lists.js';

/** A recording has its current version and the one before, which `undo` needs. It holds the chunks of both. */
export function firstVersion(id, title, chunks, vault) {
  vault.ledger.hold(each(chunks));
  return { id, title, current: { made: vault.day, chunks }, previous: null };
}

/** Puts a new version in front. The current one becomes the one before, and the one that was before it goes. */
export function nextVersion(recording, chunks, vault) {
  const next = { ...recording, current: { made: vault.day, chunks }, previous: recording.current };
  const [before, after] = [heldBy(recording), heldBy(next)];
  vault.ledger.hold(missingIn(before, after));
  vault.ledger.letGo(missingIn(after, before), vault.day);
  return next;
}

/** Those of `held` that `other` doesn't have at all. */
function missingIn(other, held) {
  const names = new Set(other.map(({ name }) => name));
  return held.filter(({ name }) => !names.has(name));
}

/** The two versions change places, so undoing twice is the same as not at all. */
export function versionBefore(recording) {
  return { ...recording, current: recording.previous, previous: recording.current };
}

export function lastVersion(recording, vault) {
  vault.ledger.letGo(heldBy(recording), vault.day);
}

/** The chunks that a recording holds, each once, however often the sound has it. The ledger counts recordings. */
export function heldBy({ current, previous }) {
  return each([...current.chunks, ...(previous?.chunks ?? [])]);
}

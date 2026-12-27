import { each, leftover } from './lists.js';

/** A recording has its current version and the one before, which `undo` needs. It holds the chunks of both. */
export function firstVersion(id, title, chunks, vault) {
  vault.ledger.hold(each(chunks));
  return { id, title, current: { made: vault.day, chunks }, previous: null };
}

/** Puts a new version in front. The current one becomes the one before, and the one that was before it goes. */
export function nextVersion(recording, chunks, vault) {
  const { current, previous } = recording;
  vault.ledger.hold(leftover(chunks, current.chunks));
  if (previous) vault.ledger.letGo(leftover(previous.chunks, current.chunks), vault.day);
  return { ...recording, current: { made: vault.day, chunks }, previous: current };
}

/** The two versions change places, so undoing twice is the same as not at all. */
export function versionBefore(recording) {
  return { ...recording, current: recording.previous, previous: recording.current };
}

export function lastVersion(recording, vault) {
  vault.ledger.letGo(each(allChunks(recording)), vault.day);
}

export function allChunks({ current, previous }) {
  return [...current.chunks, ...(previous?.chunks ?? [])];
}

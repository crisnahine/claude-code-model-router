import { Refusal } from './errors.js';
import { keep, putIn, takeOut } from './sound.js';
import { firstVersion, lastVersion, nextVersion, versionBefore } from './versions.js';

/** What the commands do to one recording. Each saves the ledger before the recording. */

function saved(vault, recording) {
  vault.ledger.save();
  vault.catalogue.save(recording);
  return recording;
}

export function take(vault, id, sound, title) {
  if (!sound.length) throw new Refusal('there is no sound in it');
  if (!vault.catalogue.has(id)) return saved(vault, firstVersion(id, title ?? id, vault.putAway(sound), vault));
  const recording = vault.catalogue.get(id);
  return saved(vault, nextVersion({ ...recording, title: title ?? recording.title }, vault.putAway(sound), vault));
}

export function copy(vault, id, other) {
  if (vault.catalogue.has(other)) throw new Refusal(`there is a recording ${other} already`);
  const { title, current } = vault.catalogue.get(id);
  return saved(vault, firstVersion(other, title, current.chunks, vault));
}

function edit(vault, id, change) {
  const recording = vault.catalogue.get(id);
  const sound = change(vault.fetch(recording.current.chunks));
  return saved(vault, nextVersion(recording, vault.putAway(sound), vault));
}

export function trim(vault, id, from, to) {
  return edit(vault, id, (sound) => keep(sound, from, to));
}

export function cut(vault, id, from, to) {
  return edit(vault, id, (sound) => takeOut(sound, from, to));
}

export function splice(vault, id, other, at) {
  if (!other.length) throw new Refusal('there is no sound in it');
  return edit(vault, id, (sound) => putIn(sound, other, at));
}

export function undo(vault, id) {
  const recording = vault.catalogue.get(id);
  if (!recording.previous) throw new Refusal(`${id} has no version before this one`);
  return saved(vault, versionBefore(recording));
}

export function withdraw(vault, id) {
  const recording = vault.catalogue.get(id);
  lastVersion(recording, vault);
  vault.ledger.save();
  vault.catalogue.remove(id);
}

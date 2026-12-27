import { bytesOf, each, leftover } from './lists.js';
import { RATE } from './sound.js';
import { allChunks } from './versions.js';

export function numbered(count, word) {
  return `${count.toLocaleString('en-US')} ${word}${count === 1 ? '' : 's'}`;
}

function clock(bytes) {
  const all = Math.floor(bytes / RATE);
  const parts = [Math.floor(all / 3600), Math.floor(all / 60) % 60, all % 60];
  return parts.map((part) => String(part).padStart(2, '0')).join(':');
}

export function list(vault) {
  return vault.catalogue.all().map(({ id, title, current }) => `${id}  ${clock(bytesOf(current.chunks))}  ${current.made}  ${title}`);
}

/** What went and what came with the last edit, as an editor hears it: a pip that is left out twice is there twice. */
export function compare(vault, id) {
  const { current, previous } = vault.catalogue.get(id);
  if (!previous) return [`${id} has one version`];
  const line = (sign) => ({ name, size }) => `${sign} ${name.slice(0, 12)}  ${numbered(size, 'byte')}`;
  return [
    ...leftover(previous.chunks, current.chunks).map(line('-')),
    ...leftover(current.chunks, previous.chunks).map(line('+')),
  ];
}

/** For each recording the bytes that it holds, and those that would come free if it were withdrawn. */
export function usage(vault) {
  const rows = vault.catalogue.all().map((recording) => {
    const held = each(allChunks(recording));
    const alone = held.filter(({ name }) => vault.ledger.holders(name) === 1);
    return `${recording.id}  ${numbered(bytesOf(held), 'byte')}  ${numbered(bytesOf(alone), 'byte')} alone`;
  });
  const waiting = vault.ledger.free().reduce((sum, [, { size }]) => sum + size, 0);
  return [...rows, `held by nobody  ${numbered(waiting, 'byte')}`];
}

/** The recordings that can't be exported, with the first chunk that each lacks. */
export function damaged(vault) {
  return vault.catalogue.all().flatMap(({ id, current, previous }) => {
    const gone = [...current.chunks, ...(previous?.chunks ?? [])].find(({ name }) => !vault.chunks.has(name));
    return gone ? [`${id} lacks chunk ${gone.name.slice(0, 12)}`] : [];
  });
}

/** Small helpers for lists of chunks, `{ name, size }`. Two chunks with the same name are the same sound. */

/**
 * What is left of `list` when the chunks of `other` are taken out of it, one for one and from the front: a chunk that is
 * in `list` three times and in `other` once is left twice. The rest keeps its order.
 */
export function leftover(list, other) {
  const taken = new Map();
  for (const { name } of other) taken.set(name, (taken.get(name) ?? 0) + 1);
  return list.filter(({ name }) => {
    const times = taken.get(name) ?? 0;
    if (times) taken.set(name, times - 1);
    return !times;
  });
}

/** Each chunk of the list once, where it comes first. */
export function each(list) {
  return [...new Map(list.map((chunk) => [chunk.name, chunk])).values()];
}

export function bytesOf(list) {
  return list.reduce((sum, { size }) => sum + size, 0);
}

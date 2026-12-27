// What JSON doesn't have, pack() writes as an object with one key that says what it is, and unpack() makes it again:
// Map, Set, Date, and the numbers that aren't finite.
//
// The state is not a tree. A hire holds the very bike, extras and customer that the state has in its lists, and a change
// to one is a change to the other. So an object that comes a second time is written as { $same: n }, for the nth object
// of the text, and is one object again after unpack().

export function pack(value) {
  const seen = new Map();
  const write = (one) => {
    if (typeof one === 'number' && !Number.isFinite(one)) return { $number: String(one) };
    if (one === null || typeof one !== 'object') return one;
    if (seen.has(one)) return { $same: seen.get(one) };
    seen.set(one, seen.size);
    if (one instanceof Date) return { $date: one.toISOString() };
    if (one instanceof Map) return { $map: [...one].map(([key, held]) => [write(key), write(held)]) };
    if (one instanceof Set) return { $set: [...one].map(write) };
    if (Array.isArray(one)) return one.map(write);
    return Object.fromEntries(Object.entries(one).map(([key, held]) => [key, write(held)]));
  };
  return write(value);
}

export function unpack(value) {
  const made = []; // in the order in which write() has seen them
  const keep = (one) => {
    made.push(one);
    return one;
  };
  const read = (one) => {
    if (one === null || typeof one !== 'object') return one;
    if ('$number' in one) return Number(one.$number);
    if ('$same' in one) return made[one.$same];
    if ('$date' in one) return keep(new Date(one.$date));
    if ('$map' in one) {
      const map = keep(new Map());
      for (const [key, held] of one.$map) map.set(read(key), read(held));
      return map;
    }
    if ('$set' in one) {
      const set = keep(new Set());
      for (const held of one.$set) set.add(read(held));
      return set;
    }
    if (Array.isArray(one)) {
      const list = keep([]);
      for (const held of one) list.push(read(held));
      return list;
    }
    const object = keep({});
    for (const [key, held] of Object.entries(one)) object[key] = read(held);
    return object;
  };
  return read(value);
}

// JSON has no Map, no Set and no Date. pack() writes each as an object with one key that says what it is, and unpack()
// makes them again.

export function pack(value) {
  if (value instanceof Map) return { $map: [...value].map(([key, one]) => [pack(key), pack(one)]) };
  if (value instanceof Set) return { $set: [...value].map(pack) };
  if (value instanceof Date) return { $date: value.toISOString() };
  if (Array.isArray(value)) return value.map(pack);
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([key, one]) => [key, pack(one)]));
  }
  return value;
}

export function unpack(value) {
  if (Array.isArray(value)) return value.map(unpack);
  if (value === null || typeof value !== 'object') return value;
  if ('$map' in value) return new Map(value.$map.map(([key, one]) => [unpack(key), unpack(one)]));
  if ('$set' in value) return new Set(value.$set.map(unpack));
  if ('$date' in value) return new Date(value.$date);
  return Object.fromEntries(Object.entries(value).map(([key, one]) => [key, unpack(one)]));
}

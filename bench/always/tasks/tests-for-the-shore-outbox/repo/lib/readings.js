/** Reads a line of the receiver, such as `KB4 2026-12-03T04:10:00Z wave=2.4 gust=17.9`. Returns null for what is no reading. */
export function readLine(line) {
  const [buoy, time, ...words] = line.trim().split(/\s+/);
  if (!/^[A-Z]+\d+$/.test(buoy ?? '') || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(time ?? '') || !words.length) return null;
  const reading = { buoy, time };
  for (const word of words) {
    const [, name, value] = /^(wave|gust|pressure)=(\d+(?:\.\d+)?)$/.exec(word) ?? [];
    if (!name || name in reading) return null;
    reading[name] = Number(value);
  }
  return reading;
}

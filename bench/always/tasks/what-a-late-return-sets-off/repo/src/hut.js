import { readFileSync } from 'node:fs';
import { createBus } from './bus.js';

const read = (path) => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), 'utf8'));

// Opens a hut on a day. `now` gives the time as a Date.
export async function openHut(name, { now = () => new Date() } = {}) {
  const common = read('config/parts.json');
  const own = read(`config/huts/${name}.json`);
  const bus = createBus({ ranks: own.ranks });
  const hut = {
    name,
    now,
    bus,
    config: { ...common.settings, ...own.settings },
    hires: new Map(read('data/hires.json').filter((hire) => hire.hut === name).map((hire) => [hire.hire, hire])),
    stock: new Map(Object.entries(read('data/stock.json')[name])),
    tickets: [],
    outbox: [],
    log: [],
  };
  const month = now().getUTCMonth() + 1;
  const parts = [...common.parts, ...(own.with ?? [])].filter((part) => {
    const months = common.months[part];
    return !(own.without ?? []).includes(part) && (!months || months.includes(month));
  });
  for (const part of parts) {
    const { start } = await import(`./parts/${part}.js`);
    start(hut);
  }
  return hut;
}

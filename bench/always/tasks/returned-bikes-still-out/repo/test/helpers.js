import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openShop } from '../src/shop.js';

// A new shop in a folder of its own, with a clock that the test moves: `at('2026-06-01T10:00')`.
export function newShop(t) {
  const folder = mkdtempSync(join(tmpdir(), 'hirebook-'));
  t.after(() => rmSync(folder, { recursive: true, force: true }));
  let time = new Date('2026-06-01T08:00:00Z');
  const now = () => time;
  const at = (text) => {
    time = new Date(`${text}:00Z`);
  };
  const open = () => openShop(folder, { now });
  const shop = open();
  shop.setRate('town', 1200, 300);
  shop.setRate('e-bike', 3200, 800);
  shop.buyExtra('child-seat', 'Child seat', 3);
  for (const id of ['T-01', 'T-02', 'T-03']) shop.buyBike(id, 'town', 'M');
  shop.buyBike('E-01', 'e-bike', 'L');
  shop.addCustomer('Imre Solberg', '555 0141');
  shop.addCustomer('Wanda Teale', '555 0177');
  return { shop, open, at, folder };
}

export const only = (bike, ...extras) => [{ bike, extras }];

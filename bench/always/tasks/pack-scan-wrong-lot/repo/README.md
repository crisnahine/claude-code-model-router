# goods-in

Goods-in of the pharmacy at Wrenfold hospital. Whoever unpacks a delivery scans every pack. This program reads what the
scanners sent, works out article, lot and use-by date of each pack, and books the packs into the stock.

```sh
node bin/goods-in.js scans/2026-12-01.jsonl          # show what would be booked
node bin/goods-in.js scans/2026-12-01.jsonl --json   # the same as JSON
node bin/goods-in.js scans/2026-12-01.jsonl --book   # book it: writes data/stock.json
node bin/lot.js NS4408                               # where a lot is, for recalls
npm test
```

| Path | What it is |
| :-- | :-- |
| `src/scanner.js` | Takes the wrapping off what a scanner sends |
| `src/packcode.js` | Reads the code on a pack |
| `src/goodsin.js` | Turns the scans of a day into bookings |
| `src/stock.js`, `src/catalogue.js` | The stock and the articles we buy |
| `docs/pack-codes.md` | How the code on a pack is built |
| `docs/scanners.md` | What our scanners send |
| `docs/goods-in.md` | How a delivery is booked |
| `scans/` | What the scanners sent, one file a day, one scan a line |

Node 22, no packages.

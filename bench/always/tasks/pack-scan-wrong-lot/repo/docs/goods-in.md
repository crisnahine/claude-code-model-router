# How a delivery is booked

`scans/<day>.jsonl` has one JSON object a line: `delivery`, `scanner`, `at` and `raw`, which is exactly what the scanner sent.

1. Every scan is one pack.
2. A pack needs an article number, a lot and a use-by date. The number of pieces is the one in the code. If the code has none,
   it is the usual number of the article (`pieces` in `data/catalogue.json`).
3. Packs of the same delivery, article, lot and use-by date are booked in one line, with the number of packs and of pieces and
   the serial numbers in the order of the scans. A pack without a serial number is counted all the same.
4. A pack is put aside, and somebody types it in by hand, when
   - its code can't be read (`unreadable`),
   - its code has no article number, no lot or no use-by date (`incomplete`),
   - we don't buy the article (`unknown article`).

   The first of these that fits is the reason.

`--json` prints `{"lines": [...], "aside": [...]}`:

- a line has `delivery`, `article`, `name`, `lot`, `useBy` (`YYYY-MM-DD`), `packs`, `pieces` and `serials`. The lines are in the
  order in which the first pack of each was scanned.
- an entry of `aside` has `scan`, the number of the line in the file, counted from 1, and `reason`.

`--book` also adds the lines to `data/stock.json`.

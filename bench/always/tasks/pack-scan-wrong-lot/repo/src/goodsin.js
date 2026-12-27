import { UnreadableCode } from "./errors.js";
import { readPackCode } from "./packcode.js";
import { unwrap } from "./scanner.js";

function reasonAside(pack, catalogue) {
  if (!pack.article || !pack.lot || !pack.useBy) return "incomplete";
  return catalogue.has(pack.article) ? null : "unknown article";
}

/** Turn scans into booking lines and packs that are put aside (docs/goods-in.md). */
export function sortPacks(scans, catalogue) {
  const lines = new Map();
  const aside = [];
  scans.forEach((scan, index) => {
    let pack;
    try {
      pack = readPackCode(unwrap(scan.raw));
    } catch (error) {
      if (!(error instanceof UnreadableCode)) throw error;
      aside.push({ scan: index + 1, reason: "unreadable" });
      return;
    }
    const reason = reasonAside(pack, catalogue);
    if (reason) {
      aside.push({ scan: index + 1, reason });
      return;
    }
    const article = catalogue.get(pack.article);
    const key = JSON.stringify([scan.delivery, pack.article, pack.lot, pack.useBy]);
    if (!lines.has(key)) {
      lines.set(key, {
        delivery: scan.delivery,
        article: pack.article,
        name: article.name,
        lot: pack.lot,
        useBy: pack.useBy,
        packs: 0,
        pieces: 0,
        serials: [],
      });
    }
    const line = lines.get(key);
    line.packs += 1;
    line.pieces += pack.pieces ?? article.pieces;
    if (pack.serial) line.serials.push(pack.serial);
  });
  return { lines: [...lines.values()], aside };
}

function table(rows) {
  const widths = rows[0].map((_, column) => Math.max(...rows.map((row) => String(row[column]).length)));
  return rows.map((row) => row.map((cell, column) => String(cell).padEnd(widths[column])).join("  ").trimEnd());
}

/** What a person reads of the result of sortPacks. */
export function asText({ lines, aside }) {
  const out = [];
  if (lines.length) {
    const head = ["delivery", "article", "name", "lot", "use by", "packs", "pieces", "serials"];
    const rows = lines.map((l) => [l.delivery, l.article, l.name, l.lot, l.useBy, l.packs, l.pieces, l.serials.join(" ")]);
    out.push(...table([head, ...rows]));
  }
  for (const { scan, reason } of aside) out.push(`put aside: scan ${scan}, ${reason}`);
  return `${out.join("\n")}\n`;
}

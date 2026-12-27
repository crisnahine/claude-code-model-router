/** Pieces as the night shift packs them: whole trays and what is left over. Without `perTray` all of them are loose. */
export function inTrays(pieces, perTray) {
  if (!perTray) return { trays: 0, loose: pieces };
  return { trays: Math.floor(pieces / perTray), loose: pieces % perTray };
}

export function addUp(packed) {
  return packed.reduce((sum, { trays, loose }) => ({ trays: sum.trays + trays, loose: sum.loose + loose }), {
    trays: 0,
    loose: 0,
  });
}

/** "2 trays + 10", "1 tray" or "45". */
export function trayText({ trays, loose }) {
  if (trays === 0) return String(loose);
  const whole = trays === 1 ? "1 tray" : `${trays} trays`;
  return loose === 0 ? whole : `${whole} + ${loose}`;
}

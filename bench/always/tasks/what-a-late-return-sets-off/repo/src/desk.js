const MINUTE = 60_000;

// Bikes of a hire come back. `damage` says for a bike what is broken: { 'S-14': 'mirror' }.
export function bringBack(hut, number, bikes, damage = {}) {
  const hire = hut.hires.get(number);
  const at = hut.now();
  const over = Math.floor((at - new Date(hire.end)) / MINUTE);
  for (const item of hire.items) {
    if (!bikes.includes(item.bike) || item.back) continue;
    item.back = at.toISOString();
    hut.bus.emit('return.taken', {
      hire,
      bike: item.bike,
      damage: damage[item.bike] ?? null,
      late: over > hut.config.grace ? over : 0,
    });
  }
}

export function callOff(hut, number) {
  const hire = hut.hires.get(number);
  hire.calledOff = true;
  hut.bus.emit('hire.called-off', { hire });
}

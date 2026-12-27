const PARTS = { light: 'front-light', mirror: 'mirror', wheel: 'wheel-28' };

export function start({ bus, tickets }) {
  bus.on('return.taken', 'workshop.look-over', ({ hire, bike, damage }) => {
    if (damage) bus.emit('bike.damaged', { hire, bike, damage });
    else bus.emit('bike.ready', { bike });
  }, { rank: 30 });

  bus.on('bike.damaged', 'workshop.open-ticket', ({ bike, damage }) => {
    tickets.push({ bike, damage });
    bus.emit('part.used', { part: PARTS[damage], count: 1 });
  }, { rank: 20 });
}

export function start({ bus, name }) {
  bus.on('return.taken', 'desk.tick-off', ({ hire }) => {
    if (hire.items.every((item) => item.back)) bus.emit('hire.closed', { hire, hut: name });
  }, { rank: 80 });

  bus.on('hire.closed', 'desk.give-back-card', ({ hire }) => {
    hire.card = null;
  }, { rank: 90 });
}

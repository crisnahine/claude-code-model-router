export function start({ bus, stock }) {
  bus.on('part.used', 'stock.count-down', ({ part, count }) => {
    const held = stock.get(part);
    held.count -= count;
    if (held.count < held.least) bus.emit('part.low', { part, count: held.count });
  });

  bus.on('part.low', 'stock.write-order', ({ part }) => {
    stock.get(part).ordered = true;
    bus.emit('order.written', { part });
  }, { when: ({ part }) => !stock.get(part).ordered });
}

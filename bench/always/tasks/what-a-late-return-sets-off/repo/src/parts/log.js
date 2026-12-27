export function start({ bus, log, now }) {
  const write = (facts, event) => log.push(`${now().toISOString()} ${event}`);
  bus.on('hire.*', 'log.hires', write, { rank: 95 });
  bus.on('bike.*', 'log.bikes', write, { rank: 95 });
}

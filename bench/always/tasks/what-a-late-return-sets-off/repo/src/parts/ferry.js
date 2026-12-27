// The last ferry leaves the harbour at 19:15, so whoever is late is walked to it.
export function start({ bus, outbox }) {
  bus.on('return.taken', 'ferry.call-skipper', ({ hire }) => {
    outbox.push({ to: 'skipper', text: `Please wait for ${hire.name}` });
  }, { when: ({ late }) => late > 0 });

  bus.on('charge.*', 'ferry.free-ticket', ({ hire, what }) => {
    if (what === 'late') hire.ferry = 'paid by us';
  });
}

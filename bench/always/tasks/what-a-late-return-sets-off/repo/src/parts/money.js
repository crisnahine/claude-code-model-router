const DAMAGE = { light: 1900, mirror: 1200, wheel: 6500 };

export function start({ bus, config }) {
  const charge = (hire, what, cents) => {
    hire.charges.push({ what, cents });
    bus.emit('charge.added', { hire, what, cents });
  };

  bus.on('return.taken', 'money.late-fee', ({ hire, late }) => {
    charge(hire, 'late', Math.ceil(late / 60) * config.lateRate);
  }, { when: ({ late }) => late > 0 });

  bus.on('bike.damaged', 'money.damage-fee', ({ hire, damage }) => {
    charge(hire, damage, DAMAGE[damage]);
  }, { rank: 60 });

  bus.on('hire.closed', 'money.settle', ({ hire }) => {
    const owed = hire.charges.reduce((sum, one) => sum + one.cents, 0) - hire.deposit;
    bus.emit(owed > 0 ? 'bill.due' : 'deposit.returned', { hire, cents: Math.abs(owed) });
  }, { rank: 40 });
}

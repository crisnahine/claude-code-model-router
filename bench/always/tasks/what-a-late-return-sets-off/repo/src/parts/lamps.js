// In the dark months, the light of each bike that comes back goes on the charger.
export function start({ bus, tickets }) {
  bus.on('return.taken', 'lamps.charge', ({ bike }) => {
    tickets.push({ bike, damage: null, charge: true });
  }, { rank: 35, when: ({ damage }) => damage !== 'light' });
}

// Customers who took the cover pay nothing for a light or a mirror. The insurer does.
import { DONE } from '../bus.js';

const COVERED = ['light', 'mirror'];

export function start({ bus, outbox }) {
  bus.on('bike.damaged', 'cover.claim', ({ hire, bike, damage }) => {
    if (!COVERED.includes(damage)) return undefined;
    outbox.push({ to: 'insurer', text: `${bike}: ${damage}, hire ${hire.hire}` });
    return DONE;
  }, { rank: 30, when: ({ hire }) => hire.cover });
}

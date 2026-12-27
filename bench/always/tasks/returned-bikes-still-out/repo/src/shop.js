import { commands } from './commands.js';
import { apply } from './events.js';
import { questions } from './questions.js';
import { emptyState } from './state.js';
import { openJournal } from './store/journal.js';
import { readSnapshot, writeSnapshot } from './store/snapshot.js';

// What a command gives back: the number of what it made.
const MADE = { 'customer-added': 'customer', hired: 'hire', waited: 'wait' };

export { Refused } from './refused.js';

// Opens the book in `folder`. `now` gives the time as a Date. What comes back has each command and each question as a
// method, and close() for the evening.
export function openShop(folder, { now = () => new Date() } = {}) {
  const { state, last } = readSnapshot(folder) ?? { state: emptyState(), last: 0 };
  const journal = openJournal(folder, last);
  for (const event of journal.sinceSnapshot()) apply(state, event);

  let open = true;
  const mustBeOpen = () => {
    if (!open) throw new Error('the shop is closed');
  };

  const shop = {
    close() {
      mustBeOpen();
      open = false;
      writeSnapshot(folder, { state, last: journal.last, at: now() });
    },
  };
  for (const [name, command] of Object.entries(commands)) {
    shop[name] = (...args) => {
      mustBeOpen();
      const at = now();
      const event = journal.write({ at: at.toISOString(), ...command(state, at, ...args) });
      apply(state, event);
      return event[MADE[event.type]] ?? null;
    };
  }
  for (const [name, question] of Object.entries(questions)) {
    shop[name] = (...args) => {
      mustBeOpen();
      return question(state, now(), ...args);
    };
  }
  return shop;
}

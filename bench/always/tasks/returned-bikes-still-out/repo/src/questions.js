// The questions. They change nothing, and what they answer is plain data: JSON holds all of it.
import { feeFor } from './money.js';
import { Refused } from './refused.js';
import { itemsOut, openJobs } from './state.js';
import { MINUTE, dueText } from './time.js';

const byKey = (key) => (a, b) => (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0);

function known(map, key, what) {
  const one = map.get(key);
  if (!one) throw new Refused(`there is no ${what} ${key}`);
  return one;
}

export const questions = {
  // The bikes that can go out now.
  rack(state, now, kind) {
    return [...state.bikes.values()]
      .filter((bike) => bike.place === 'rack' && (kind === undefined || bike.kind === kind))
      .map(({ id, kind: its, size, km }) => ({ bike: id, kind: its, size, km }))
      .sort(byKey('bike'));
  },

  bike(state, now, id) {
    const { kind, size, place, hire, km, serviceAt } = known(state.bikes, id, 'bike');
    return { bike: id, kind, size, place, hire, km, kmToService: serviceAt - km };
  },

  // What is out, and how many minutes over its end.
  out(state, now) {
    return [...state.hires.values()].flatMap((hire) => itemsOut(hire).map(({ bike }) => ({
      hire: hire.number,
      bike: bike.id,
      name: hire.customer.name,
      phone: hire.customer.phone,
      due: dueText(hire.due),
      late: Math.max(0, Math.floor((now - hire.due) / MINUTE)),
    })));
  },

  hire(state, now, number) {
    const hire = known(state.hires, number, 'hire');
    return {
      hire: number,
      customer: hire.customer.number,
      from: hire.from.toISOString(),
      due: dueText(hire.due),
      bikes: hire.items.map(({ bike, back }) => ({ bike: bike.id, back: back && back.toISOString() })),
      fee: hire.fee,
      ifBackNow: itemsOut(hire).reduce((sum, item) => sum + feeFor(item, hire, now), hire.fee),
    };
  },

  customer(state, now, number) {
    const { name, phone, owes } = known(state.customers, number, 'customer');
    const hires = [...state.hires.values()].filter((hire) => hire.customer.number === number);
    return { customer: number, name, phone, owes, hires: hires.map((hire) => hire.number) };
  },

  extras(state) {
    return [...state.extras.values()]
      .map(({ id, name, owned, out }) => ({ extra: id, name, owned, free: owned - out }))
      .sort(byKey('extra'));
  },

  workshop(state) {
    return openJobs(state).map(({ number, bike, what, since }) => ({ job: number, bike: bike.id, km: bike.km, what, since: since.toISOString() }));
  },

  // Who waits for a bike, and how many there are in the rack for them.
  waiting(state) {
    return state.waiting.map(({ number, customer, kind, size, since }) => ({
      wait: number,
      name: customer.name,
      phone: customer.phone,
      kind,
      size,
      since: since.toISOString(),
      free: [...state.bikes.values()].filter((bike) => bike.place === 'rack' && bike.kind === kind && bike.size === size).length,
    }));
  },
};

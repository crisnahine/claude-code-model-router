// The commands. Each one looks whether it can be done and gives the event to write, or throws Refused.
import { Refused } from './refused.js';
import { itemsOut } from './state.js';

const SERVICE = 'service';

function found(map, key, what) {
  const one = map.get(key);
  if (!one) throw new Refused(`there is no ${what} ${key}`);
  return one;
}

function whole(value, what, least = 0) {
  if (!Number.isInteger(value) || value < least) throw new Refused(`${what} must be a whole number from ${least}`);
  return value;
}

function free(state, id) {
  const bike = found(state.bikes, id, 'bike');
  if (bike.place !== 'rack') throw new Refused(`${id} isn't in the rack: ${bike.place}`);
  return bike;
}

function outWith(state, hire, bike) {
  const item = itemsOut(found(state.hires, hire, 'hire')).find((one) => one.bike.id === bike);
  if (!item) throw new Refused(`${bike} isn't out with hire ${hire}`);
  return item.bike;
}

const nextJob = (state, what) => ({ job: state.counted.jobs + 1, what });

// The job for a bike that comes back after `km` more, or null.
function jobAfter(state, bike, km, damage) {
  if (damage) return nextJob(state, damage);
  return bike.km + km >= bike.serviceAt ? nextJob(state, SERVICE) : null;
}

function end(due, now) {
  if (due === null || due === undefined) return null;
  const at = new Date(due);
  if (Number.isNaN(at.getTime()) || at <= now) throw new Refused(`the end of a hire must be a time to come: ${due}`);
  return at.toISOString();
}

export const commands = {
  buyBike(state, now, bike, kind, size) {
    if (state.bikes.has(bike)) throw new Refused(`there is a bike ${bike} already`);
    found(state.rates, kind, 'rate for');
    return { type: 'bike-bought', bike, kind, size };
  },

  buyExtra(state, now, extra, name, count) {
    return { type: 'extra-bought', extra, name, count: whole(count, 'the number', 1) };
  },

  setRate(state, now, kind, day, late) {
    return { type: 'rate-set', kind, day: whole(day, 'the rate per day'), late: whole(late, 'the late rate') };
  },

  addCustomer(state, now, name, phone) {
    return { type: 'customer-added', customer: state.counted.customers + 1, name, phone };
  },

  changeCustomer(state, now, customer, { name, phone }) {
    found(state.customers, customer, 'customer');
    return { type: 'customer-changed', customer, name, phone };
  },

  // Most customers pay as they take the bike, so this can be more than they owe.
  pay(state, now, customer, cents) {
    found(state.customers, customer, 'customer');
    return { type: 'paid', customer, cents: whole(cents, 'the money', 1) };
  },

  // items: [{ bike, extras: [id, …] }, …]
  lend(state, now, customer, items, due) {
    found(state.customers, customer, 'customer');
    if (items.length === 0 || new Set(items.map((item) => item.bike)).size !== items.length) {
      throw new Refused('a hire has one bike or more, each of them once');
    }
    const wanted = new Map();
    for (const { bike, extras = [] } of items) {
      free(state, bike);
      for (const extra of extras) wanted.set(extra, (wanted.get(extra) ?? 0) + 1);
    }
    for (const [extra, count] of wanted) {
      const { name, owned, out } = found(state.extras, extra, 'extra');
      if (owned - out < count) throw new Refused(`only ${owned - out} of ${name} left`);
    }
    return {
      type: 'hired',
      hire: state.counted.hires + 1,
      customer,
      items: items.map(({ bike, extras = [] }) => ({ bike, extras })),
      due: end(due, now),
    };
  },

  extend(state, now, hire, due) {
    if (itemsOut(found(state.hires, hire, 'hire')).length === 0) throw new Refused(`hire ${hire} is over`);
    return { type: 'extended', hire, due: end(due, now) };
  },

  // The bike comes back early, and `by` goes out in its place with the same extras.
  swap(state, now, hire, bike, by, km, damage = null) {
    const early = outWith(state, hire, bike);
    free(state, by);
    return { type: 'swapped', hire, bike, by, km: whole(km, 'the distance'), job: jobAfter(state, early, km, damage) };
  },

  giveBack(state, now, hire, bike, km, damage = null) {
    const known = outWith(state, hire, bike);
    return { type: 'returned', hire, bike, km: whole(km, 'the distance'), job: jobAfter(state, known, km, damage) };
  },

  openJob(state, now, bike, what) {
    free(state, bike);
    return { type: 'job-opened', bike, ...nextJob(state, what) };
  },

  finishJob(state, now, job) {
    if (found(state.jobs, job, 'job').done !== null) throw new Refused(`job ${job} is done`);
    return { type: 'job-done', job };
  },

  wait(state, now, customer, kind, size) {
    found(state.customers, customer, 'customer');
    return { type: 'waited', wait: state.counted.waiting + 1, customer, kind, size };
  },

  stopWaiting(state, now, wait) {
    if (!state.waiting.some((one) => one.number === wait)) throw new Refused(`nobody waits with number ${wait}`);
    return { type: 'stopped-waiting', wait };
  },
};

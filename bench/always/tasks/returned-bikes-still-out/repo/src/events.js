// What each event of the journal changes. The commands have checked an event before it's written, so nothing is
// refused here. An event runs once as it happens, and again when the journal is read.
import { feeFor } from './money.js';
import { endOf } from './time.js';

export const SERVICE_EVERY = 800; // km

const changes = {
  'bike-bought'(state, { bike, kind, size }) {
    state.bikes.set(bike, { id: bike, kind, size, place: 'rack', hire: null, km: 0, serviceAt: SERVICE_EVERY });
  },

  'extra-bought'(state, { extra, name, count }) {
    const known = state.extras.get(extra);
    if (known) known.owned += count;
    else state.extras.set(extra, { id: extra, name, owned: count, out: 0 });
  },

  'rate-set'(state, { kind, day, late }) {
    state.rates.set(kind, { day, late });
  },

  'customer-added'(state, { customer, name, phone }) {
    state.customers.set(customer, { number: customer, name, phone, owes: 0 });
    state.counted.customers = customer;
  },

  'customer-changed'(state, { customer, name, phone }) {
    const known = state.customers.get(customer);
    if (name !== undefined) known.name = name;
    if (phone !== undefined) known.phone = phone;
  },

  'paid'(state, { customer, cents }) {
    state.customers.get(customer).owes -= cents;
  },

  'hired'(state, { hire, customer, items, due }, at) {
    const made = { number: hire, customer: state.customers.get(customer), from: at, due: endOf(due), items: [], fee: 0 };
    for (const item of items) {
      const bike = state.bikes.get(item.bike);
      const extras = item.extras.map((id) => state.extras.get(id));
      for (const extra of extras) extra.out += 1;
      handOver(made, bike, extras, state.rates.get(bike.kind));
    }
    state.hires.set(hire, made);
    state.counted.hires = hire;
  },

  'extended'(state, { hire, due }) {
    state.hires.get(hire).due = endOf(due);
  },

  'swapped'(state, { hire, bike, by, km, job }, at) {
    const made = state.hires.get(hire);
    const item = itemOf(made, bike);
    takeBack(state, item, km, job, at);
    handOver(made, state.bikes.get(by), item.extras, item.rate);
    item.extras = [];
  },

  'returned'(state, { hire, bike, km, job }, at) {
    const made = state.hires.get(hire);
    const item = itemOf(made, bike);
    for (const extra of item.extras) extra.out -= 1;
    takeBack(state, item, km, job, at);
    const fee = feeFor(item, made, at);
    made.fee += fee;
    made.customer.owes += fee;
  },

  'job-opened'(state, { bike, job, what }, at) {
    openJob(state, state.bikes.get(bike), { job, what }, at);
  },

  'job-done'(state, { job }, at) {
    const done = state.jobs.get(job);
    done.done = at;
    done.bike.place = 'rack';
    if (done.what === 'service') done.bike.serviceAt = done.bike.km + SERVICE_EVERY;
  },

  'waited'(state, { wait, customer, kind, size }, at) {
    state.waiting.push({ number: wait, customer: state.customers.get(customer), kind, size, since: at });
    state.counted.waiting = wait;
  },

  'stopped-waiting'(state, { wait }) {
    state.waiting = state.waiting.filter((one) => one.number !== wait);
  },
};

function itemOf(hire, bike) {
  return hire.items.find((item) => item.bike.id === bike && item.back === null);
}

function handOver(hire, bike, extras, rate) {
  bike.place = 'out';
  bike.hire = hire.number;
  hire.items.push({ bike, extras, rate, back: null });
}

function takeBack(state, item, km, job, at) {
  const { bike } = item;
  item.back = at;
  bike.place = 'rack';
  bike.hire = null;
  bike.km += km;
  if (job) openJob(state, bike, job, at);
}

function openJob(state, bike, { job, what }, at) {
  bike.place = 'workshop';
  state.jobs.set(job, { number: job, bike, what, since: at, done: null });
  state.counted.jobs = job;
}

export function apply(state, { type, at, ...rest }) {
  changes[type](state, rest, new Date(at));
}

// What the program knows while the shop is open. events.js is the only place that changes it.

export function emptyState() {
  return {
    bikes: new Map(), // by id
    extras: new Map(), // by id
    customers: new Map(), // by number
    rates: new Map(), // by kind of bike
    hires: new Map(), // by number
    jobs: new Map(), // by number
    waiting: [], // who came first is first
    counted: { customers: 0, hires: 0, jobs: 0, waiting: 0 },
  };
}

export function itemsOut(hire) {
  return hire.items.filter((item) => item.back === null);
}

export function openJobs(state) {
  return [...state.jobs.values()].filter((job) => job.done === null);
}

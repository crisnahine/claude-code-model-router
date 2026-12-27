// A star for each hire that comes back in time and whole.
export function start({ bus }) {
  bus.on('hire.closed', 'stars.add', ({ hire }) => {
    if (hire.charges.length === 0) hire.stars = (hire.stars ?? 0) + 1;
  });
}

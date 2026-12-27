/** What is kept of a recording for each silence that is over. docs/recordings.md says why. */

const AROUND = 10 * 60_000;

export function clips(events) {
  return events
    .filter(({ type }) => type === 'sound')
    .map(({ at, since }) => ({ from: since - AROUND, to: at + AROUND }));
}

export function command({ from, to }) {
  const name = new Date(from).toISOString().replace(/[-:]|\.\d+/g, '');
  return `recorder cut --from ${new Date(from).toISOString()} --to ${new Date(to).toISOString()} --keep 2y silence-${name}.flac`;
}

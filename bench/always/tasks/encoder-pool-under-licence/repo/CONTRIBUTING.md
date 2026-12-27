# Working on Gantry

- Node 22 and what comes with it. No packages.
- A module gets what it needs from whoever makes it: the box, the clock, the store. Only `bin/gantry.js` makes the real ones, and
  nothing else calls `setTimeout` or `Date.now`. So the tests can say what happens when.
- A promise that fails and that nobody waits for ends the process, and with it every relay. So there is none.
- What a part promises is in docs/. If you change a promise, change the page with it.
- `npm test` runs the tests. Each part has a file of its own in tests/, and `tests/helpers.js` has a box, a clock and a store for them.
- What the studio or the partners notice gets a line under "Next" in CHANGELOG.md.

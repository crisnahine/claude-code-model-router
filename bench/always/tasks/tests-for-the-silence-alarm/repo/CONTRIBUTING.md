# Working on Lookout

Two technicians look after this between other things. If something is hard to read, one of us will get it wrong at three in the morning.

## Code

- Node 22 and what comes with it. No packages.
- What the program promises is in docs/. When the code and a page differ, one of them has a fault: ask which.
- Only `bin/lookout.js` reads the clock and prints. Everything else gets the time and gives back what there is to say.
- Times are milliseconds in the code, and dB are plain numbers.

## Tests

- `npm test` runs them all. We use `node:test` and `node:assert/strict`.
- One file for one module: `tests/roster.test.js` is for `lookout/roster.js`.
- A test uses what a page in docs/ promises, and expects what the page says. What a page leaves open may change any day, so no test holds on to it: not to the
  words of an error, and not to a key that the page doesn't name.
- Write out what you expect, as numbers. A test that works it out with the same rules proves nothing.
- Where a rule has a limit, test the last value on one side and the first on the other. Where it has an exception, test the exception, too.
- A default is a promise like any other.
- No test waits, reads the clock or draws a number. Tests write files in a temporary folder alone.

## Changelog

What the studio or the people on duty notice gets a line in CHANGELOG.md. Tests don't.

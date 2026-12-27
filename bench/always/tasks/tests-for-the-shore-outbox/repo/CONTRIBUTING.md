# Working on shorelink

- Node 22, its own modules and no packages.
- A test file for each part, `tests/PART.test.js`, with `node:test` and `node:assert/strict`.
- Tests don't wait for real time to go by and don't use the network. `tests/helpers.js` has a clock and a weather office for them.
  A test that passes only now and then is worse than none.
- Tests go by what the page in `docs/` promises. What a page leaves open may be different tomorrow, so no test may depend on it.
- Tests use what a part exports and nothing else of it.

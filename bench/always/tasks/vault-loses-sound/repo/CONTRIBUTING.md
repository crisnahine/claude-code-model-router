# Working on Strongroom

Three of us do this beside our work in the archive. Keep it small enough to be read in one evening.

## Code

- Node 22 and what comes with it. No packages.
- What the program promises is in docs/. If you change a promise, change the page with it.
- Only `cli.js` asks what day it is. Everything else gets the day.
- A vault is written with `files.js`, so that a power cut leaves the old file or the new one.
- People run other versions of Strongroom on other machines. A vault that an older version has written must work with the
  new one, and nobody should have to do anything for that.

## Tests

- `npm test` runs them all.
- A test goes through `main()` of `cli.js`, as people do, and looks at what comes out: the lines, the exit code, the exported
  sound, the files in chunks/. How the numbers in between are kept may change any day.
- Add your tests in a file of your own or below the ones that are there. Don't change those.

## Changelog

What people will notice, a mended fault too, gets a line under "Next" in CHANGELOG.md. Say what was wrong for them, not
which function it was. The version number is set by whoever makes the release.

# How we write code here

- Node 22, JavaScript modules, no packages.
- A command prints its result as JSON on the standard output and ends with status 0.
- Something that can't be done is a `Refused` (`src/errors.js`) with a short code. The command then prints
  `{"error": {"code": ..., "message": ...}}` on the standard error, ends with status 1, and has changed nothing. A command that was
  typed wrongly ends with status 2.
- Amounts are compared in whole micrograms (`src/amounts.js`). 0.1 + 0.2 isn't 0.3 here either.
- Nobody calls `new Date()` for the time of day. `now` comes from the command line and is handed on.
- `src/store.js` reads and writes files, each through a new file that takes the old one's place. Everything else works on what it
  read.
- Text is sorted by its characters (`<`), not by the rules of a language.

# Working on larder

- Node 22, modules, no packages. Lines have at most 120 characters in `src/` and `test/`.
- A mistake in the arguments or the data is a `LarderError`. Its message goes to someone in the bakery, so it says which
  code, file or day is wrong.
- A command is a function that takes the book and its options and returns the text. It's in the list in `src/main.js`
  and has a section in [docs/commands.md](docs/commands.md), in the order of the alphabet.
- Each command has tests in `test/<command>.test.js` that run it through `main`, as `test/helpers.js` does.

# Guides

A guide is a longer text, such as how to cross a stream or a tour of five days. Each one is a file in data/guides/, and its name is
its address: `long-causey.md` becomes `guides/long-causey.html`.

## Writing one

The first line is the title, behind `# `. After that:

- `## ` begins a heading. It gets a link of its own.
- An empty line separates paragraphs. Lines that begin with `- ` make a list.
- `**bold**`, `*slanted*`, and `[words](address)` for a link.
- `[[14]]` is a link to walk number 14, with its title.

Nothing else is special. In particular, a `_` is just a character, for a reason that comes next.

## Links to headings

The name for a link to a heading, its anchor, follows the rules for slugs without a limit ([slugs.md](slugs.md)), but for one: the
underscore stays. Way points are called `wp_04` or `ford_2` in our GPS files, headings name them, and the app on people's
phones opens `guides/long-causey.html#wp_04-the-ford` with the name from the file. It doesn't know our rules and would miss a
heading called `wp-04-the-ford`.

A heading that gives nothing is called `part`. When two headings of a guide get the same anchor, the second one has `-2`
behind it, the third `-3`.

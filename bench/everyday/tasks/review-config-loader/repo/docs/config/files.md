# The files

A configuration file is UTF-8 text. Its name ends in `.conf`.

```
# Seats and holds
[booking]
currency = EUR
hold = 15m              # until the customer has paid
notice = "Please be at the gate 20 minutes before  "

[booking.routes]
open = wexholm-tarn
    tarn-skerry
    skerry-wexholm
```

## Lines

- An empty line, and a line whose first character after blanks is `#` or `;`, says nothing.
- `[name]` starts a section. A name is made of small letters, digits and `_`. Dots make a section within a section:
  `[booking.routes]`. A section can come more than once in a file, and its keys add up.
- `key = value` sets a key in the section. Keys have the same letters as sections. A key before the first section is an
  error.
- `key += value` adds to a key ([below](#adding-to-a-list)).
- `@include path` and `@include? path` read another file ([below](#including-files)).
- An indented line goes on with the value of the key above it, on a new line of that value, or is the value if that is
  empty so far. Comment lines may stand in between. An indented line with no key directly above it, as after a section, an empty line or an `@include`, is an
  error, and so is one after a value in quotes.
- Anything else is an error.

## Values

Blanks at both ends of a value don't count. An empty value, as in `prefix =`, is a value: the key is set, to the empty
text.

**Comments after a value.** A `#` starts a comment when a blank or a tab stands before it. A `#` with anything else before
it is part of the value:

| Line | Value |
| :-- | :-- |
| `gate = 4 # the old quay` | `4` |
| `page = https://wexholm.example/#board` | `https://wexholm.example/#board` |
| `ticket = A#17 # sample` | `A#17` |
| `prefix = # none` | the empty text |

A `;` within a line is always part of the value.

**Quotes.** A value that starts with `"` goes to the next `"`, and everything in between counts, blanks and `#` too. In it,
`\"` is a quote, `\\` a backslash, `\n` a new line and `\t` a tab; any other character after a backslash is an error. After
the closing quote only a comment may follow. In a value that doesn't start with a quote, quotes and backslashes are
characters like any other.

**A key that is set twice** has the later value.

## Adding to a list

`key += value` puts the value on a new line after what the key holds so far, which makes it one more entry of a
[list](values.md#lists). What the key holds so far is everything that was read before this line: further up in the file,
in a file it includes, and in the layers below. If the key isn't set yet or is empty, `+=` is the same as `=`. An
empty `+=` adds nothing to a key that is set.

So a terminal adds a route in its `local.conf` without copying the list of the head office:

```
[booking.routes]
open += skerry-outer
```

## Including files

`@include path` reads another file as if its lines stood there. What it sets wins over what came before the line, and what
comes after the line wins over it.

- A path is relative to the folder of **the file that holds the line**. That is so at every depth: when `a.conf` includes
  `shared/b.conf`, an `@include c.conf` in `b.conf` means `shared/c.conf`. So a folder of shared files can be moved or
  copied as a whole.
- The included file starts without a section. After it, the including file goes on in the section it was in.
- With `@include?` a file that doesn't exist is passed over. With `@include` it is an error.
- A file that includes itself, also through others, is an error. To include one file from two places is fine.

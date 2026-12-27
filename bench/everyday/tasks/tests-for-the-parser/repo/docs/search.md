# Search

This is what people can type into the search box, or behind `find` on the command line. `parse(text)` in
`pigeonhole/query.py` reads it. The page says what `parse` makes of a text. What a term then finds is in
[cases.md](cases.md#how-a-search-looks-at-a-case).

## What comes out

`parse` returns a `Query(terms, sort)`:

- `terms` is a tuple of `Term`s in the order in which they were typed. A case has to fit all of them.
- `sort` is the order of the list, `"newest"` unless the text asks for another.

A `Term(field, values, negated)` is one thing to look for:

- `field` is the name of the field, in small letters. For a word or a phrase without a field it is `"text"`.
- `values` is a tuple. A case fits the term when it fits one of them.
- `negated` is `True` when the case must not fit.

Both are named tuples. They are defined in `pigeonhole/terms.py` with `QueryError`, and `pigeonhole/query.py` offers all three
as well. So `boiler -tag:closed-block` gives

    Query((Term("text", ("boiler",), False), Term("tag", ("closed-block",), True)), "newest")

## Words and phrases

White space separates the terms: spaces, tabs and line breaks, as many as there are. A text without anything else in it gives a
`Query` without terms. That isn't an error, since the box is empty when the page opens.

Nobody in the office thinks about capitals. Words, phrases and the values of fields all come out in small letters.

Double quotes make one term of several words: `"no hot water"`. The white space between the quotes stays as it was typed.
Within them `\"` stands for a quotation mark and `\\` for one backslash. A backslash before any other character is just a
backslash and stays, and so does one outside quotes. The term ends with the closing mark, so the next one can begin right behind
it, without a space. A phrase with nothing in it, `""`, is left out.

A quotation mark opens a phrase only as the first character of a term, behind its `-` if it has one, or of a field's value.
Further on it is a character like any other: people look for a `19"` monitor or the `3/4"` tap. Single quotes never mean
anything, as in `o'brien`.

## Leaving things out

A `-` in front of a term negates it, whether it is a word, a phrase or a field: `-invoice`, `-"gas leak"`, `-status:closed`. Only
the first character of the term counts for that. `e-mail` is one word, and `--draft` leaves out `-draft`. A `-` with white space or
nothing behind it is a word.

## Fields

| Field | Value |
| :-- | :-- |
| `from:` | A part of the sender's name or address |
| `to:` | A part of the mailbox's address |
| `tag:` | One tag, or several |
| `status:` | `open`, `waiting` or `closed`, one or several |
| `before:`, `after:` | A day |
| `sort:` | `newest`, `oldest` or `waiting` |

The name of a field may be typed in capitals, or with some. A word with a colon whose first part is none of these names is an
ordinary word, colon and all: `10:30`, `re:boiler`, `https://wrenfield.example`.

The value begins right behind the colon. It goes on to the next white space or, if it starts with a quotation mark, to the closing
one: `from:"ada moss"`.

`tag:` and `status:` take several values with commas between them: `tag:heating,water`. Empty places are skipped, as in
`tag:heating,,water,`, and a value that is there already isn't taken a second time. Between quotes a comma doesn't separate
anything. The other fields take one value, and a comma is a part of it: `from:moss,ada` looks for `moss,ada`.

A day is written with four, two and two digits, such as `2026-03-01`, and has to exist. `parse` gives it as a `datetime.date`.

`sort:` is no term. It sets the `sort` of the `Query`, wherever it stands in the text, and when there are several, the last one
counts.

## Terms that come twice

A term that has the same field, the same values in the same order and the same sign as an earlier one is left out, and the
earlier one keeps its place. `boiler`, `-boiler` and `tag:boiler` are three terms, and `tag:heating,water` and
`tag:water,heating` are two.

## Limits

A search has up to 12 terms. The 13th is an error. What is left out, and `sort:`, don't count.

## Errors

`parse` raises a `QueryError`, a kind of `ValueError`, for:

- a quotation mark that opens a phrase or a value and is never closed
- a field without a value: `tag:`, `from:""`, `tag:,` or `tag: heating` with a space behind the colon
- a status or an order that isn't in the table
- a day that isn't written as above or doesn't exist
- `-sort:`, since an order can't be left out
- a 13th term

Its `position` says where in the text the fault is, so that the page can put the cursor there. The first character has position 0.
It is the place where the faulty term begins, with its `-` if it has one, and not the place of the value. For a mark that is
never closed it is the place of that mark.

Two things are open, and nobody should count on them: the words of the message, and which fault is reported when a text has
more than one.

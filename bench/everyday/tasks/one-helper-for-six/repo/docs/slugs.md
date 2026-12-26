# Slugs

A slug is a title in the form in which it can stand in an address or a file name: `Miller's Dale & the Long Causey` becomes
`millers-dale-and-the-long-causey`.

## The rules

1. Signs that Unicode knows as another way to write a plain character count as that one (NFKD): `ﬁ` is `fi`, `²` is `2`.
2. All letters are small.
3. A letter loses its accent: `é` is `e`, `å` is `a`. Seven letters aren't a plain letter with an accent, and we write them like
   this: `ß` ss, `æ` ae, `œ` oe, `ø` o, `ð` d, `þ` th, `ł` l.
4. An apostrophe vanishes, the straight one `'` and the curly one `’`.
5. `&` is the word `and`.
6. Whatever else isn't a letter from a to z or a digit becomes a hyphen, and several of them in a row become one. A slug has no
   hyphen at its beginning or its end.
7. Where there is a limit, the slug is cut to that many characters. If a hyphen is then at the end, it goes. A word may be
   cut in two.

A title without any letter or digit gives an empty slug. Each place that needs one decides what it does then.

## Where we use them

| Where | At most | When it's empty |
| :-- | :-- | :-- |
| The address of a walk | 60 characters | `walk-` and the number of the walk |
| The name of a photo | 40 characters, before the number | `photo` |
| The page of a tag | no limit | an error: such a tag is a slip |
| The id of an entry in the feed | 80 characters | `untitled` |

Addresses of the site before 2020 and links to the headings of a guide look like slugs. They have rules of their own, in
[old-links.md](old-links.md) and [guides.md](guides.md).

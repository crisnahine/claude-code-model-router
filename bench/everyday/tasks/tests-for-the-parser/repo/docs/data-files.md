# The files in data/

| File | What it holds | Who changes it |
| :-- | :-- | :-- |
| `cases.json` | A store with some cases to try things on. The real one is on the office machine | nobody |
| `routing.json` | Rules for teams and tags ([routing.md](routing.md)) | anybody in the office |
| `holidays.json` | Days on which the office is closed, by year | Ines, each November |
| `templates/` | The standard replies ([replies.md](replies.md)) | anybody in the office |

The store is one JSON object: `next` is the next number to give, and `cases` is a list of cases as in [cases.md](cases.md). It is
written to a new file that then takes the place of the old one, so a power cut leaves one or the other.

The names and addresses in `cases.json` are made up.

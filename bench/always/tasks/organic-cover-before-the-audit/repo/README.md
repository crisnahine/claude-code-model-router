# Organic records

What the purchasing department of Dunmorrow Bakeries keeps on record about its organic ingredients: who delivered them,
and which certificates the suppliers had. All records up to 30 November 2026 are complete.

| Where | What |
| :-- | :-- |
| `policy/organic-cover.md` | The rules by which a delivery is covered by certificates |
| `deliveries/<month>/<bakery>.csv` | The lines of the delivery notes that arrived at a bakery in that month |
| `deliveries/corrections.md` | Slips in these lists, found later |
| `certificates/` | The certificates as the three control bodies sent them, a file for each version |
| `letters/` | Letters and e-mails about certificates, by date |
| `registers/companies.csv` | The companies with their codes and the names they had before |
| `registers/items.csv` | The items that we buy, with the group of goods as the certificates name it |
| `tools/note.js` | `node tools/note.js DN-30479` prints a delivery note with the names written out |

In the lists, `made_at` is the site at which the goods were made. The first six digits of a `lot` are the day on which
they were made. The other columns say what they are. A number such as DN-30479 is there once in all lists, but a note
can have several lines.

# Architecture

One package, `tollbook`, with no state of its own. An invoice is a function of the account file and the catalogue.

```
account file -> journal -> timeline -> proration --> invoicing -> render (the e-mail)
                  |            |           |             |     -> ledger (the finance system)
                zones       periods      money          tax
```

| Module | What it does |
| :-- | :-- |
| `journal` | Reads an account file, checks it and gives each entry its day. |
| `zones` | Turns the journal's UTC moments into days at the customer's place. |
| `periods` | Which days belong to which period. |
| `timeline` | What stands on each day, and which days bring a change. |
| `proration` | The credit and the charge for a change within a period. |
| `tax` | The taxes under an invoice. |
| `invoicing` | Puts an invoice together. |
| `preview` | The same for a change that hasn't been made yet. |
| `catalog` | The price list and the tax rates. |
| `money` | Rounding, sharing out and printing amounts. |
| `render`, `ledger` | An invoice as text, and as postings. They work nothing out again. |
| `dunning` | When to remind. |
| `revenue` | Monthly recurring revenue, for the board. |
| `cli` | The commands of `python3 -m tollbook`. |

A number that a customer sees comes out of `invoicing` or `preview`, never out of `render`, `ledger` or a page.

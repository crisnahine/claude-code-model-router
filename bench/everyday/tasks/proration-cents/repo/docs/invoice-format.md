# Account files, invoices and previews

Other services import three functions. Their names, arguments and results are fixed:

| Function | Who calls it |
| :-- | :-- |
| `tollbook.invoicing.build(raw, number)` | The nightly run and the customer's "Invoices" page |
| `tollbook.invoicing.build_all(raw, up_to)` | The finance export |
| `tollbook.preview.change(raw, at, plan, seats)` | The "Change plan" page |

`raw` is an account file's JSON, as a dict. Each function also takes a `catalog` as its last argument, for tests.

## The account file

| Field | Meaning |
| :-- | :-- |
| `account` | The account's id |
| `name` | The customer's name, for the printed invoice |
| `timezone` | The name of a time zone, such as `Europe/Berlin` |
| `currency` | `USD`, `EUR` or `GBP` |
| `tax_region` | A region of `data/tax_rates.json` |
| `interval` | `month` or `year`. It never changes: a customer who moves from one to the other gets a new account. |
| `cost_centres` | Optional: how the ledger shares out the revenue |
| `journal` | What happened, in order of time |

Each entry of the journal has `at`, a moment in UTC such as `2026-03-09T14:05:00Z`, and `type`:

| `type` | Further fields | Meaning |
| :-- | :-- | :-- |
| `start` | `plan`, `seats` | The account begins. Always the first entry, and only that. |
| `change` | `plan`, `seats` | From now on this plan with this many seats. One of the two can be the same as before. |
| `coupon` | `percent` | A coupon of 1 to 100 percent |
| `coupon_end` | | No coupon any more |
| `addon` | `addon` | An add-on is ordered |
| `addon_end` | `addon` | An add-on is given up |
| `cancel` | | The account ends. Nothing comes after it. |

An entry can also have `by` and `note`, which don't matter for billing. A file that breaks one of these rules raises
`tollbook.errors.JournalError`, or `tollbook.errors.CatalogError` for a currency or a tax region that we don't have.

## The invoice

`build` gives the invoice of period `number`, counted from 1, as a dict, or `None` where
[the rules](billing-rules.md) give no line. The journal is taken as complete: what stands at its end stands in every
later period too.

```json
{
  "account": "larkmoor-cycles",
  "number": 2,
  "period": {"from": "2026-05-04", "to": "2026-06-03"},
  "currency": "EUR",
  "lines": [
    {"kind": "credit", "item": "starter", "quantity": 1, "from": "2026-04-24", "to": "2026-05-03", "days": 10,
     "amount": -463, "tax_class": "standard"},
    {"kind": "charge", "item": "team", "quantity": 3, "from": "2026-04-24", "to": "2026-05-03", "days": 10,
     "amount": 2790, "tax_class": "standard"},
    {"kind": "plan", "item": "team", "quantity": 3, "from": "2026-05-04", "to": "2026-06-03", "days": 31,
     "amount": 8370, "tax_class": "standard"}
  ],
  "subtotal": 10697,
  "taxes": [{"class": "standard", "base": 10697, "rate": 19000, "amount": 2032}],
  "total": 12729
}
```

- All amounts are whole cents, as int. `from` and `to` are both included.
- `kind` is `credit`, `charge`, `plan` or `addon`. `item` is the code of the plan or add-on.
- `quantity` is the seats that are billed. For an add-on it is 1.
- A line of 0 cents is listed like any other.
- `taxes` is in alphabetical order of the classes. `rate` is as in `data/tax_rates.json`, in thousandths of a percent.

## The preview

`preview.change` tells what a change at the moment `at` would bring if it were the next entry of the journal:

| Field | Meaning |
| :-- | :-- |
| `from` | The day from which the change would count |
| `period_ends` | The last day of the period it falls in |
| `days` | The days that are credited and charged |
| `credit`, `charge` | The amounts of the two lines, the credit below zero |
| `before_tax` | Their sum |

If the invoice would have no adjustment for that day, `days` and the three amounts are 0.

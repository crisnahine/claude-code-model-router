# Lists

| List | Sorts | Filters | Without `sort` |
| :-- | :-- | :-- | :-- |
| `/jobs` | `number`, `opened`, `due`, `boat`, `customer` | `status`, `customer` (a number), `due_before` (a day) | `number` |
| `/parts` | `number`, `name`, `shelf`, `stock`, `price` | `supplier`, `short` (1: the stock is below the minimum) | `name` |
| `/customers` | `number`, `name`, `town` | `town` | `name` |
| `/invoices` | `number`, `issued`, `total`, `paid`, `customer` | `customer` (a number), `open` (1: not paid yet) | `number` |

A list is an object with three fields:

```json
{"entries": [{"number": 1001, "boat": "Perdita"}], "total": 148, "next": "WyJqb2JzIiwi"}
```

`total` is how many entries the whole list has with these filters. What the fields of an entry mean is in [api.md](api.md).

## Order

`sort=due` is rising and `sort=-due` falling. The order is complete, so that two entries never change places by chance:

1. Numbers go by size, and days and times by the calendar. Text goes letter by letter without regard to capitals: `A` to `Z` count as `a` to `z`, and every other character has its place in Unicode. That is what SQLite calls `NOCASE`.
2. Entries without a value, where the field is `null`, come after all the others. That is so in rising and in falling order.
3. Entries with equal values come in the rising order of their numbers. That, too, is so in rising and in falling order.

## Pages

`size` is how many entries a page has, from 1 to 200, and 50 if it isn't given. `next` is the token for the page after this one. It goes into the parameter `after`, with the same sort and the same filters. After the last page, `next` is `null`; there is never an empty page behind a token, unless entries have gone in the meantime.

Whoever follows `next` from the first page to the last gets the whole list in its order: each entry once, none twice and none left out, whatever the sort and the size.

People work while a list is read. So a page doesn't count from the top, but goes on at the place where the last entry of the page before stood when that page was made. It does so even if this entry has gone since, or has another value now. An entry that was in the list all the time and kept its value comes once. One that is new or has changed comes if its place lies ahead.

## Tokens

A token is a word without a meaning for whoever gets it. It is good for one list in one order, and anywhere else the answer is 400 `bad_token`, as it is for a word that was never a token. `size` can change from page to page.

Tokens don't run out. The screen in the shed and the bookkeeper's export keep one while the server restarts, also when it comes back with a new version of Slipway, and go on with it.

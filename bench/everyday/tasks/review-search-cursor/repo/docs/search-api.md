# The search API

`GET /v1/search` gives the products of a shop that match, a page at a time.

## Parameters

| Name | Meaning |
| :-- | :-- |
| `shop` | Needed: `norrvik`, `port-selwyn` or `dunmarrow` |
| `q` | Words to look for, eight at most. A product must have each of them in its name, brand or tags. |
| `category` | One category, such as `rope` |
| `brand` | One brand |
| `min_price`, `max_price` | In euro cents, both included. A product without a price never matches these. |
| `in_stock` | `1` leaves out what we don't have |
| `added_since` | A date such as `2026-11-23`. Only products added on that day or later |
| `sort` | `relevance` (the default), `price`, `-price`, `name` or `newest` |
| `limit` | Products for each page, 24 if left out. More than 100 counts as 100. |
| `cursor` | Where to go on: the `next` of the answer before |
| `page` | The old way: a page number, starting at 1. [Below](#the-old-way-page-numbers) |

A parameter that we don't know is ignored. One with a value that makes no sense gives `400 bad_request`.

## The order

| `sort` | Order |
| :-- | :-- |
| `relevance` | The best match first |
| `price` | The lowest price first |
| `-price` | The highest price first |
| `name` | From A to Z |
| `newest` | The latest `added_on` first |

- Products that are equal in this follow each other by `id`, from low to high. That is so in every order, also in
  `-price`, `newest` and `relevance`.
- A product whose price is "on request" has `price_cents: null`. It comes after all that have a price, in `price` and in
  `-price`.

## The answer

```json
{
  "items": [
    {"id": "P-10418", "name": "Braided dock line 12 mm", "brand": "Tarnholm", "category": "rope",
     "price_cents": 2450, "in_stock": true, "added_on": "2026-10-02"}
  ],
  "next": "WzEsIm..."
}
```

- `next` is the cursor for the next page, or `null` when there is no more. **Only `null` means the end.** A page can hold
  fewer products than `limit`, even none, and still have a `next` ([cursors.md](cursors.md#short-pages)).
- Follow `next` until it is `null` and you get every matching product once.
- There is no count of all matches. Nobody showed it, and it took longer than the search.

Send the same parameters with a cursor as with the request that gave it. `limit` alone may change on the way.

## Errors

The body is `{"error": {"code": "...", "message": "..."}}`.

| Status | `code` | When |
| :-- | :-- | :-- |
| 400 | `bad_request` | A parameter makes no sense, or `page` and `cursor` came together |
| 400 | `bad_cursor` | The cursor was not made by us, or was changed |
| 400 | `cursor_mismatch` | The cursor belongs to a search with other parameters |
| 404 | `not_found` | No such path or product |
| 410 | `cursor_expired` | The cursor is more than 24 hours old. Start again without one. |
| 429 | `slow_down` | Too many requests. The header `Retry-After` has the seconds to wait. |

## The old way: page numbers

A request with `page` is answered as it always was, until 30 June 2027. The apps of our partners need that time.

```json
{"items": [], "total": 131, "page": 1, "pages": 6}
```

`total` includes products that the shop may not show. Such an answer has no `next`.

A request without `page` is a request by cursor, and `total`, `page` and `pages` are not in its answer. Until now it
meant page 1.

## The other calls

- `GET /v1/facets` takes the same filters and gives how many products match for each category and brand:
  `{"categories": {"rope": 14}, "brands": {"Tarnholm": 5}}`. That includes products that the shop may not show.
- `GET /v1/products/{id}?shop=norrvik` gives one product, in the form above.

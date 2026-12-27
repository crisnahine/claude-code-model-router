# Paging by cursor

Decided on 19 November 2026 by Wenche Aldermoor (API), Ruben Castellane (shops) and Imke Thorsvall (partners).

## Why

With page numbers, a product that was added or sold out while somebody turned the page moved all the others, so people saw
one twice and missed another. The database also had to read all pages before the one that was asked for.

A cursor says after which product to go on. The query then starts right there.

## What a cursor holds

| Part | What for |
| :-- | :-- |
| A version | So that we can change the rest. A cursor of another version counts as expired |
| A fingerprint of the search | A cursor of one search makes no sense in another |
| When it was made | It lives for 24 hours |
| The sort value and the `id` of the last product that was read | Where to go on |
| A signature | Nobody else can make one |

- **The fingerprint covers every parameter that decides which products come, and in which order**: the shop, all filters
  and the sort. A cursor that comes with other values is refused with `cursor_mismatch`, since going on would leave
  products out without a word. `limit` is not part of it: a person may turn a phone and want longer pages.
- **A cursor is safe in a URL as it is.** It has only letters, digits, `-`, `_` and `.`. Partners paste it behind
  `&cursor=`, and so does our client, without any encoding.
- The sort value can be `null`, for a product without a price.

## Short pages

Whether a shop may show a product depends on its agreement with the brand and on embargoes. Both change at any minute and
aren't in the catalog. So the query doesn't know them. The API reads `limit` products and then leaves out those that the
shop may not show. A page can therefore be short or empty in the middle of a list.

The cursor goes on after the last product that was *read*, also if that one was left out.

## What we accept

- A product whose price changes while somebody turns the pages can come twice or not at all.
- An embargo that ends while somebody turns the pages doesn't bring a product back on an earlier page.
- Nobody can jump to page 7 any more. In a year of logs, 0.2 percent of the visits went further than page 5.

# 9. One cache for all customers

2 June 2026, accepted.

Tiles, styles and places are the same for every customer, so one cache serves all of them. The key of an entry is the path with
the query. What a customer may see is decided before the cache is asked, by scope.

We looked at one cache for each customer. It was easier to reason about, and it had a hit rate of 11% instead of 64%.

Only answers with status 200 are kept. An entry holds the response itself, so nobody may change a response after it was put in
the cache or after it was taken out. Make a new one (`Response.with_headers`).

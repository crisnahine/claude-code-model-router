# Rate limits by plan

Agreed with sales and the support desk on 14 January 2027. Until now nothing is limited: a customer with a loop in a script
slows down the maps of all others. This page says what the gateway has to do about it.

## 1. Buckets

1.1 A limit is a *bucket* of tokens with a *rate* (tokens per minute) and a *burst* (the most that it holds). A bucket is full
when it is used for the first time.

1.2 A bucket fills all the time, a 60,000th part of its rate in each millisecond, until it is full. Parts of a token count, and
they are counted exactly: a request that comes in the very millisecond in which its tokens are there goes through, no matter
how many requests looked at the bucket before.

1.3 A request has a *cost* in tokens (section 3). It takes that from two buckets:

- the **key's bucket**, one for each key. A key that replaces another (`replaces` in `config/customers.json`) goes on with
  the bucket of that key instead of getting its own, so that the rotation of a key gives nobody a fresh burst. That goes for
  a chain of keys too.
- the **pool**, one for each customer, for all its keys together. Customers with the same `organisation` have one pool
  between them instead of one each.

1.4 The request goes through when both buckets have what it costs. Otherwise it is refused and takes nothing from either.

1.5 A cost above the burst of a bucket counts, for that bucket, as the burst. The request then needs that bucket full and
empties it.

## 2. The numbers

2.1 By plan:

| Plan | Key: rate | Key: burst | Pool: rate | Pool: burst | Requests a day |
| :-- | --: | --: | --: | --: | --: |
| `trial` | 40 | 10 | 40 | 10 | 200 |
| `starter` | 130 | 30 | 350 | 70 | 5,000 |
| `business` | 700 | 90 | 1,800 | 240 | no limit |
| `scale` | 2,300 | 250 | 7,000 | 800 | no limit |

Customers on the old plan `basic` have the numbers of `starter`.

2.2 Some customers have agreed numbers of their own. Where a cell is empty, the number of the plan holds. A key number is for
each of the customer's keys.

| Customer | Key: rate | Key: burst | Pool: rate | Pool: burst | Requests a day |
| :-- | --: | --: | --: | --: | --: |
| `cust_harbourline` |  |  | 3,000 | 700 |  |
| `cust_oxbow` | 260 | 45 |  |  |  |
| `cust_fernside` |  |  | 9,000 | 500 |  |
| `cust_quillfen` | 600 | 60 |  |  |  |
| `cust_tansybank` |  |  |  |  | 60 |

2.3 The pool of an organisation has the highest pool rate and the highest pool burst that any of its customers has, agreed
numbers included. The two can come from different customers. Customers that are suspended and customers on the plan
`internal` don't count here. The key numbers and the requests a day stay those of each customer.

2.4 *Requests a day* is how many requests of a customer, over all its keys, go through in one day from midnight to midnight
UTC. It counts requests, not tokens. When they are used up, further requests are refused until midnight and take no tokens. A
request that is refused, for whatever reason, isn't counted.

## 3. What a request costs

3.1 By the group of its route in `config/routes.json`:

| Group | Tokens |
| :-- | --: |
| `tiles`, `account` | 1 |
| `search` | 2 |
| `terrain` | 3 |
| `routing` | 5 |
| `matrix` | 10 |
| `export` | 20 |
| `batch` | see 3.3 |

3.2 In the group `export` only `POST` costs that much, since it starts an export. The other methods cost 1.

3.3 In the group `batch` a request costs 1 token for each 10 addresses, or part of 10, in the list `addresses` of its JSON body,
and never less than 1. A body that has no such list costs 1.

3.4 A request that the gateway answers from its cache costs 1, whatever its group.

## 4. What is not limited

4.1 These requests are exempt. They take no tokens, they don't count as requests of the day, and they go through even when
the buckets are empty:

- Routes of the group `status`, with or without a key.
- Customers on the plan `internal`.
- These keys, until the end of the given day in UTC. From the next day on the key is limited like any other. The exemption is for
  the key itself, not for a key that replaces it.

| Key | Exempt until the end of | Why |
| :-- | :-- | :-- |
| `key_ox_migrate` | 2027-03-31 | moves its saved places over from the old API |
| `key_hb_probe` | 2026-12-31 | load test of the ferry timetable |
| `key_cv_import` | 2027-06-30 | first import of the parcel register |

4.2 The limits are applied after steps 1 to 4 of `architecture.md`. A request that ends in one of those steps (a preflight, or
an answer of 401, 403, 404, 405, 413 or 415) takes nothing and counts for nothing. A request that the limits refuse gets no
answer from the cache and reaches no service. It has its line in the access log like any other (`logging.md`).

4.3 When a service fails, the customer doesn't pay for it. If the gateway answers 502 or 504, or the service itself answers with
any status from 500 up, the request gives back what it took from each bucket, and it isn't counted as a request of the day.

## 5. What the customer sees

5.1 A refused request is answered with 429 and the body of `errors.md`. The code is `quota_exhausted` when the requests of
the day are used up, also if a bucket is short at the same time. Otherwise it is `rate_limited`.

5.2 A 429 has the header `Retry-After`: the time until both buckets have what the request costs now and, if the requests of the
day are used up, the next midnight UTC has come. It is the longest of these waits, when no other request comes in between, in
whole seconds, rounded up. So it is never 0.

5.3 Every response to a request that the limits looked at, so also a 429, a cached answer and a failed one, tells about one of
the two buckets in these headers:

| Header | Value |
| :-- | :-- |
| `RateLimit-Scope` | `key` or `pool`: which bucket the other three are about. |
| `RateLimit-Limit` | Its burst. |
| `RateLimit-Remaining` | The whole tokens in it after the request, rounded down. |
| `RateLimit-Reset` | The time until it is full if nothing more is taken, in whole seconds, rounded up. 0 when it is full. |

The bucket is the one with the smaller `RateLimit-Remaining`. If they are the same, it is the key's. "After the request" is
after 4.3 has given tokens back.

5.4 Exempt requests, and those of 4.2 that end before the limits, have none of these headers.

5.5 A script in a browser sees only the headers that `Access-Control-Expose-Headers` names. The four headers of 5.3 and
`Retry-After` have to be among them.

## 6. What the support desk sees

`admin.customer_report(gateway, customer_id, now)` gets a new key, `limits`:

```json
{
  "pool": {"limit": 70, "remaining": 41, "reset": 5},
  "keys": {
    "key_dt_1": {"limit": 30, "remaining": 1, "reset": 14},
    "key_dt_2": {"limit": 30, "remaining": 30, "reset": 0}
  },
  "day": {"limit": 5000, "used": 312}
}
```

6.1 `limit`, `remaining` and `reset` of a bucket are the numbers of 5.3 at `now`. A bucket that was never used is full. The pool
is the one that the customer draws on, so for a customer in an organisation it is the shared one.

6.2 `keys` has every key that the customer has in the config, whatever its status. A key that goes on with the bucket of another
key shows that bucket. A key that is exempt at `now` has null.

6.3 `day` has the requests of the day of `now` that were counted. It is null for a customer without such a limit.

6.4 `limits` is null for a customer on the plan `internal`.

6.5 A report changes nothing about the buckets or the count of the day. The desk can ask for a `now` that is still to come, to
see when a customer can go on. The requests after such a report come at their own, earlier times.

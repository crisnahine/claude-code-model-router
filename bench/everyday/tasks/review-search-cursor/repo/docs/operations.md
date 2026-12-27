# Operations

## Settings of the API

| Variable | Meaning | Default |
| :-- | :-- | :-- |
| `PORT` | Where it listens | 8080 |
| `CATALOG_FILE` | The SQLite file. Without it, the catalog is filled from `data/`. | none |
| `CURSOR_SECRET` | The key for the signatures, the same on every machine. Needed with `CATALOG_FILE`. | `local` |
| `CACHE_SECONDS` | How long an answer is kept, 0 for not at all | 30 |
| `REQUESTS_A_MINUTE` | For each shop and address | 300 |

## The cache

Each machine keeps the answers of the last 30 seconds in memory. A request with the same parameters gets the same answer
from there. In the morning that is 60 percent of the requests, most of them for the first page of a category.

## The jobs

They ask the API like everybody else. `API_URL` says where it is.

| Job | When | What it does |
| :-- | :-- | :-- |
| `newArrivals.ts` | Monday 06:00 | A mail to each shop: how many products came in the last seven days, and the newest eight. No mail if there were none. |
| `priceFeed.ts` | every night | All products of a shop that are in stock and have a price, as CSV for the price comparison sites |
| `stockReport.ts` | every night | What is out of stock, by category, for the buyers |

`stockReport.ts` pages by number. It is due to be written anew in spring, so we leave it as it is for now. That is fine
until 30 June 2027.

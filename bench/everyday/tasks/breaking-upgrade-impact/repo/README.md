# Pellworth

The back end of Pellworth Grocers: the catalogue, baskets, orders, delivery slots and accounts behind the web shop and
the app. It is one Python package, `pellworth/`, that runs as a web service and as a handful of timers.

| Folder | What is in it |
| :-- | :-- |
| `pellworth/infra/` | Settings, the database, the caches and what we built around them. |
| `pellworth/catalog/` | Products, category pages, pictures, search. |
| `pellworth/basket/` | Baskets and coupons. |
| `pellworth/orders/` | Price quotes, order numbers, tracking. |
| `pellworth/delivery/` | Delivery slots, routes and drivers. |
| `pellworth/accounts/` | Sessions, profiles, limits on what one visitor can do. |
| `pellworth/reports/` | Sales and stock figures for the office. |
| `pellworth/ops/` | Warm-up, purge and health. |
| `tools/backfill/` | A script that the data team runs by hand, in an environment of its own. |
| `typings/` | Type stubs for libraries that come without. |
| `docs/` | Notes, and the changelogs of libraries that we watch. |

We run Python 3.11 in production and cache servers of version 7.2. Caches are made in one place,
`pellworth/infra/caches.py`, and imported from there.

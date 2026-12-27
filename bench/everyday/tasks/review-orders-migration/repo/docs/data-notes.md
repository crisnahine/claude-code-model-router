# What the tables hold

Counted on 30 November 2026. `samples/` has 120 orders as they are stored, with
their lines and products.

| Table | Rows | New rows a day |
| :-- | --: | --: |
| `orders` | 6,140,000 | 7,200 |
| `order_lines` | 15,900,000 | 18,500 |
| `payments` | 6,300,000 | 7,400 |
| `shipments` | 5,800,000 | 6,900 |
| `orders_archive` | 2,410,000 | 0 |

## Channels and their references

`orders.channel` says where an order came from: `web` is our own shop, `harbourmart` and `plinthly` are marketplaces.

`orders.external_ref` is the number that the marketplace gave the order. It is empty for `web`. Each marketplace counts
for itself, and never uses a number twice. Both began at 100000, so about 210,000 references occur in both, for two
orders that have nothing to do with each other.

A marketplace sends each order until we confirm it. The same order can therefore be in two files, and it must be stored
once. No order of a marketplace is stored twice today.

## Order numbers

`orders.number` is ours, `T` and seven digits, from the row `order_number` in `counters`. The numbers go up. Some are
never used, and that is fine.

## Times

Columns of type `timestamptz` hold a moment, and the service gives and takes them in UTC. `created_at` is one.

Columns of type `timestamp` are older. They hold what the clock on the wall of the shop said, in Europe/Amsterdam. In
this schema that is `orders.status_at` and `orders_archive.closed_at`. In the hour that comes twice in October we take
the first one.

## Lines

A line is never changed after the order was placed. A customer who wants something else gets a refund and a new order.

## Empty values

- `customer_id` is empty for a guest and for a marketplace order.
- `carrier` and `carrier_cost` are empty until the parcel is handed over.
- `bill_name` and the other `bill_*` columns are empty together, or `bill_company` alone is empty.

## The archive

`orders_archive` has the orders that were closed before 2022, moved there by hand in one go. It keeps the old column
names and the old values for good: tax law wants them as they were. Orders v2 leaves it alone, and so does every later
change.

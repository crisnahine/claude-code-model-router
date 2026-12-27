# Records

One JSON file holds all records, by collection and id. Records are never deleted. Days are written `2026-12-14` and mean
the calendar day at the bakeries. Money is in cents, without VAT.

| Collection | Id | Fields |
| :-- | :-- | :-- |
| `bakeries` | `weirside` | `name` |
| `suppliers` | `mill` | `name`, `email`, `terms` ([suppliers.md](suppliers.md)) |
| `items` | `rye` | `name`, `supplier`, `packKg`, `safetyKg`, `tiers` |
| `stock` | `weirside/rye` | `kg`, what is there now |
| `usage` | `weirside/rye/2026-12-14` | `kg`, what was used on that day. The scales write it in the evening |
| `orders` | `O-1042` | `bakery`, `supplier`, `status`, `created`, `deliveryDay`, `lines`, and `sentAt` and `approvedBy` once they are known |

`packKg` is in whole or half kilos, and an item is only sold in whole packs. An item without `safetyKg` needs none, and
one without a record in `stock` isn't there.

`tiers` has the price in cents per kilo by the quantity of the line, and there is always one from 0 on. An item with
`{ "0": 140, "25": 132, "100": 118 }` costs 140 cents a kilo for less than 25 kg, 132 from 25 kg on and 118 from 100 kg
on.

## Orders

A line of an order has the `item`, the `kg` that were ordered, the `received` kilos and the `centsPerKg` that held for
the order. An item is in one line of an order at most.

| Status | |
| :-- | :-- |
| `waiting` | Purchasing has to approve it |
| `approved` | It hasn't gone to the supplier yet. The next run sends it |
| `sent` | The mail server has accepted it, at `sentAt`. Nothing has arrived |
| `part-delivered` | Some of it has arrived |
| `delivered` | All of it has arrived |
| `cancelled` | It won't be sent |

Until version 3 of the program, an order had a single `item` with its `kg`, `received` and `centsPerKg` in the order
itself, an item had one `centsPerKg`, and an order that hadn't been sent was `new`. The program brings such records into
the new form when it opens the file.

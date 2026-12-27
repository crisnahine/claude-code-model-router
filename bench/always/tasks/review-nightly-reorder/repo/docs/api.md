# API

The gateway signs people in and hands us `user` with a `name` and a `role`, and for a head baker the `bakery`. It lets
nobody through who isn't signed in.

| Route | Who | What |
| :-- | :-- | :-- |
| `GET /orders?status=` | Purchasing: all. Head bakers: those of their bakery | The orders |
| `POST /orders` | Purchasing, and the head baker of the bakery | An order by hand: `bakery`, `item`, `kg`, `deliveryDay` |
| `POST /orders/:id/approve` | Purchasing | A `waiting` order becomes `approved` |
| `POST /orders/:id/change` | Purchasing, and the head baker of the order's bakery | Other kilos in a `waiting` order: `item`, `kg` |
| `POST /orders/:id/cancel` | Purchasing, and the head baker of the order's bakery | Cancels an order that isn't sent |
| `POST /orders/:id/receive` | Purchasing, and the head baker of the order's bakery | Goods that have arrived: `item`, `kg` |
| `POST /invoices` | Purchasing | Compares an invoice with what arrived: `order`, `lines` with `item` and `cents` |
| `GET /stock/:bakery` | Purchasing, and the head baker of the bakery | The stock |

- 400 is for a body that isn't right, 403 for somebody who may not do that, 404 for an order that there isn't, and 409
  for an order that is in the wrong state.
- `change` takes any number of kilos, not only whole packs. With 0 the line goes, and with its last line the order is
  cancelled. The price is that of the tier for the new kilos. The order goes on waiting, whatever it is worth then.
- `receive` takes more than was ordered. Suppliers round up, and we keep it.

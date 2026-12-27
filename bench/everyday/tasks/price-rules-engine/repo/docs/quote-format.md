# What quote() takes and gives

`counter.quoting.quote(order)` prices one order. The web shop, the till and `counter/invoices.py` depend on this
format. It holds from January 2027; what is new against 2026 is marked.

## The order

```json
{
  "customer": "C1006",
  "date": "2027-02-14",
  "promotion": "GRIT15",
  "delivery": {"method": "deliver", "postcode": "LV3 8QT"},
  "lines": [
    {"sku": "AB-103", "quantity": 12},
    {"sku": "FX-301", "quantity": 250}
  ]
}
```

- `customer` is an account in `data/customers.csv`.
- `date` is the order's date. From January 2027 every order that `quote()` is given is dated in 2027.
- `promotion` (new) is what the customer typed in the promotion box: text in any mix of upper and lower case, or null.
  The key can be missing, which means the same as null.
- `delivery` is `{"method": "deliver", "postcode": ...}` or `{"method": "collect"}`. A postcode is in upper case, with one
  space between its two halves.
- `lines` holds at least one line. A quantity is a whole number of 1 or more, in the unit that the product is sold in.
  The same product can be on several lines, as when a customer splits an order by job.

`quote()` raises `counter.errors.OrderError` for an order without lines, a quantity that isn't a whole number of 1 or
more, a customer or a product that we don't have, and a postcode whose area we don't deliver to. A promotion code that we
don't have is no error.

## The quote

```json
{
  "customer": "C1006",
  "date": "2027-02-14",
  "promotion": "GRIT15",
  "lines": [
    {"sku": "AB-103", "quantity": 12, "gross": 0, "discount": 0, "rebate": 0, "net": 0},
    {"sku": "FX-301", "quantity": 250, "gross": 0, "discount": 0, "rebate": 0, "net": 0}
  ],
  "goods": 0,
  "rebate": 0,
  "small_order_charge": 0,
  "delivery": 0,
  "vat": 0,
  "total": 0
}
```

(The zeros stand for amounts.) Every amount is an `int`, in pence, and never below zero.

| Key | What it is |
| :-- | :-- |
| `promotion` (new) | The code of the promotion, as the policy spells it, when it took something off this order. Otherwise null. |
| `lines` | One entry for each line of the order, in the order's own order. Lines are never merged. |
| `gross` | Quantity times price. |
| `discount` | What a trade discount or a promotion takes off the line, after every limit. |
| `rebate` (new) | The line's part of the order rebate. |
| `net` | `gross` less `discount` less `rebate`. |
| `goods` | The sum of the lines' `net`. |
| `rebate` (new) | The order rebate: the sum of the lines' `rebate`. |
| `small_order_charge` (new) | The charge for a small order, or 0. |
| `delivery` | All that the customer pays for delivery, before VAT. 0 for an order that is collected. |
| `vat` | The VAT of the order. |
| `total` | `goods`, `small_order_charge`, `delivery` and `vat` together. |

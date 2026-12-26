# The JSON of an order

Partners and our own shop read this. It was promised in 2023 and doesn't change with orders v2: the old words for a state
stay, and amounts stay strings with the currency's number of decimals.

```json
{
  "number": "T0412207",
  "channel": "web",
  "currency": "EUR",
  "total": "59.85",
  "discount": "0.00",
  "refunded": "0.00",
  "status": "paid",
  "status_at": "2026-11-28T09:14:02+00:00",
  "ship_to": {"name": "...", "company": null, "street": "...", "postcode": "...", "city": "...", "country": "NL"},
  "bill_to": {"name": "...", "company": "...", "street": "...", "postcode": "...", "city": "...", "country": "DE"},
  "lines": [{"sku": "KT-1180", "quantity": 3, "unit_price": "19.95", "vat_rate": "0.210"}]
}
```

- `bill_to` is always there. Without a billing address of its own it repeats `ship_to`.
- `status_at` is in UTC.
- An amount in yen has no decimals (`"2400"`), one in dinar has three (`"4.500"`).

| Call | Answer |
| :-- | :-- |
| `GET /orders/{number}` | 200 with the order, or 404 |
| `POST /orders/{number}/cancel` | 200 with the order, 404, or 409 if it can't be cancelled any more |
| `POST /orders/{number}/refund` with `{"amount": "5.00"}` | 200 with the order, 400 for a bad amount, 404, or 409 if there is less left to refund |
| `PUT /orders/{number}/address/{kind}` | 200 with the order, 400, 404, or 409 once it is shipped |

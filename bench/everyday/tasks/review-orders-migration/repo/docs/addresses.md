# Addresses

## Today

Each order has its shipping address in `ship_name`, `ship_company`, `ship_street`, `ship_postcode`, `ship_city` and
`ship_country`. The columns `bill_*` hold a billing address if the customer gave another one. That is so for about 11
percent of the orders. Otherwise they are empty.

## Orders v2

`order_addresses` has one row with `kind` = `shipping` for each order, and a second one with `kind` = `billing` for an
order whose customer gave another billing address. An order without that row is billed to its shipping address. We don't
copy the shipping address into a billing row.

`company` is empty for a private person. Everything else is always there.

## Who uses which

- The carrier gets the shipping address, one label for each order.
- The invoice shows the billing address, or else the shipping address.
- VAT follows the country that the goods go to, so the shipping address, also when there is a billing address.

A customer can change either address until the order is shipped.

# Money

## Today

Amounts are `numeric(12,3)` in the unit of the order's currency: 19.95 euros is `19.950`, 2,400 yen is `2400.000`.

## Orders v2

Amounts are whole numbers of the currency's smallest unit, in columns that end in `_minor`. How many of them make one
unit depends on the currency. `currencies.exponent` has it, and `orders/money.py` has the same list:

| Currency | Exponent | One unit is |
| :-- | --: | :-- |
| EUR, GBP, SEK, DKK, PLN, CHF, USD | 2 | 100 minor units |
| JPY, ISK | 0 | 1 minor unit |
| KWD, BHD | 3 | 1000 minor units |

So 2,400 yen is `2400` and 4.500 Kuwaiti dinar is `4500`. About 3 percent of the orders are in a currency whose exponent
isn't 2.

All amounts of an order are in the order's currency, those of its lines too. There is one exception. **What the carrier
bills us, `carrier_cost`, is always in euros**, whatever the order was paid in, because both carriers send one invoice
in euros. Its new column is `carrier_cost_cents`, and its name says so.

An old amount never has more decimals than its currency allows. `to_minor` raises an error for one that does.

## Sums

- The total of an order is the sum of its lines, quantity times unit price, minus the discount. Prices include VAT.
- `refunded` is what the customer got back so far. It is never more than the total.

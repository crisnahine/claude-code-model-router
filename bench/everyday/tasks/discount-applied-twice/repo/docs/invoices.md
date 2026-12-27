# From the lines to the invoice

1. The **goods** are the sum of the lines.
2. The **coupon** comes off the goods, if they come to the least amount that the coupon asks for. A coupon takes off either
   some per cent, half a cent rounded up, or a fixed amount, but never more than the goods. If the goods stay below the least
   amount, the coupon stays on the order and takes off nothing.
3. The **delivery** depends on the zone of the customer. It is free when the goods less the coupon come to the amount from
   which the zone is free.
4. The **VAT** is 8 % of all that, half a cent rounded up.

None of this is stored. It is worked out from the lines whenever somebody asks.

## The zones

| Zone | Delivery | Free from |
| :-- | --: | --: |
| `town` | 4.50 | 60.00 |
| `valley` | 7.50 | 120.00 |
| `islands` | 14.00 | 250.00 |

## The invoice

It has a line for each product with the number of pieces, the price of a piece after its discount and the sum. Where a line
has a discount, the rate stands behind it. An agreed price is marked with `agreed`.

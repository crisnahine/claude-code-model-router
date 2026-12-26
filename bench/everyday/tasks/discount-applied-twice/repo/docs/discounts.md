# Prices and discounts

## One discount for a line

A line of an order gets **one** discount or none. There are three that it could get:

- the **standing rate** of the customer, which we agree once a year,
- the **quantity rate** of the product, which depends on how many pieces the line has,
- the rate of an **offer** that runs on the day of the order, for the product itself or for its group.

The line gets the highest of them. They are never added up, and one never comes off after another.

## What a piece costs

The list price is the one that the product has on the day of the order. The discount comes off the price of one piece, and
half a cent is rounded up. That price times the number of pieces is what the line costs.

A bag for 8.90 with 7 % off costs 8.277, so 8.28. Ten of them cost 82.80, not 82.77.

## Agreed prices

What was agreed on the phone (`--price`) is the price of a piece as it is. No discount comes off it, and it stays whatever
else changes about the order: the number of pieces, the other lines or the customer.

## When an order changes

Until it leaves, an order can be changed, and with it the discounts: with more pieces a line can reach a quantity rate, and
with fewer it can lose it. So all lines are worked out anew when a line or the customer changes, and only then. Afterwards
the order costs exactly what it would cost if the customer had ordered all this at once, **on the day on which the order was
placed**. The prices, the standing rate and the offers of that day count, also for a line that is added later. The day of the
change plays no part.

An order that is repeated is a new order, with a day of its own.

## Coupons

A coupon isn't a discount of a line. It comes off the sum of the whole order and leaves the lines as they are. See
[invoices.md](invoices.md).

# VAT

Our prices have the VAT in them. The rate is that of the branch's country on the trading day of the order, in basis
points: 700 is 7 percent.

For each order the VAT is `total × bps / (10000 + bps)`, rounded to a whole hundredth, a half up. A refund's VAT is worked out
the same way and taken off. The VAT of a day, a month or a rate is the sum of the VAT of its orders, so that a report
agrees with the receipts to the cent.

When a rate changes, the new one holds from the start of the trading day in `from`, not from midnight. The tax offices
of all our countries accept this for places that are open at night.

We sell eat-in and take-away at one rate. Where the law has two, the branch's country has the one that its accountant
gave us.

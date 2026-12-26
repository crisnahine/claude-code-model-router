# 1. Amounts are whole cents

2023-02-14, accepted

Tollbook's forerunner kept amounts as floats and rounded when it printed them. Sums on the page were off by a cent, and
the auditors asked why. Since then an amount is an int that counts cents, everywhere, from the price list to the ledger.
Where a rule needs a fraction, we multiply first and divide last, in ints, and `money.divide` is the one place that
rounds.

We looked at `decimal`. It would do, but its rounding depends on a context that any library may change, and ints are
quicker to read in a test.

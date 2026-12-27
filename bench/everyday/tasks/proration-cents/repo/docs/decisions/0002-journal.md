# 2. The journal is the only truth

2023-03-02, accepted

An account is the list of what happened to it, with UTC moments. We don't store "the current plan", periods or invoices.
Each is worked out from the journal whenever somebody asks.

- An invoice from two years ago can be drawn up again at any time, for an auditor or a court.
- A correction is a new entry, so we can always see who changed what.
- It costs a little time: a journal with 200 entries takes about a millisecond. We measured, and don't cache.

The moments are UTC since our servers write them. What a customer means by "the 9th" is the business of the billing
rules, and of `zones`.

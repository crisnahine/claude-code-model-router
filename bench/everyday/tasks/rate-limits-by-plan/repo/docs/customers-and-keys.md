# Customers and keys

`config/customers.json` is written by the billing system each night and read at the start.

- A **customer** has one plan: `trial`, `starter`, `business`, `scale`, or `internal` for our own tools. `basic` is what
  `starter` was called until 2025, and some old accounts still have it.
- `status` is `active` or `suspended`. Billing suspends a customer whose invoice is 60 days late.
- `organisation` is set for customers that belong together, such as the branches of one firm. Each has a plan and invoices of
  its own. It is null for most.
- A customer has one or more **keys**. A key has `scopes` (what it may do), a `status` (`active` or `revoked`) and
  `expires`, the last day on which it works, in UTC, or null.
- `replaces` is set when a customer rotates a key: it holds the id of the key that the new one takes over from. Both work
  until the old one is revoked or expires. A key that was rotated twice gives a chain.

Tokens start with `tm_`. The access log and the reports show the id of a key, never its token.

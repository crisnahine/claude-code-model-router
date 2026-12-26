# ledger

The books: every payment, refund and payout. Tier 1. Owned by payments.

- An entry is never changed. A mistake is put right by a second entry that takes it back.
- `reconcile` closes the year twice and compares the two. It has found three bugs that no other test found, so we require
  it.
- Three people approve a deployment to production: that is what the auditors were told, and it is in our handbook.
- The entries have a payment's number and amount. Who paid is in checkout, not here.

On the first three working days of a month finance closes the books. Ask them before you deploy then.

# checkout

Baskets and card payments. Tier 1. Owned by payments.

- Card numbers go from the page to the bank. We see them in the terminals at the counters alone, and never store them.
- `integration` talks to the bank's sandbox. It is down on the first Sunday of each month, from 04:00 to 06:00.
- `e2e` has two suites. `terminals` drives the four card terminals in the test lab. Only one run at a time can have them,
  so the job may wait for its turn.

If payments fail for one kind of card, look at the bank's status page first. If they fail for all, roll back.

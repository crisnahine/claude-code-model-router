# Payments service

The payout side of the platform. Each folder is a package; the tests for a package sit beside the folders as
`test_<package>.py`, and `python3 -m unittest discover` runs them all.

- `ledger/`: wallet balances held in the shared store, and the worker that applies jobs to them.
- `fees/`, `currency/`: fee tables and amounts in the minor unit.
- `routing/`: payout lanes, their windows and their retry rules.
- `risk/`, `compliance/`: scores, holds and checks before a payout.
- `payouts/`: running a batch of jobs, statements, cut-offs and notices.
- `reports/`: totals and listings.
- `logs/`: worker logs from the night of the incident.

Workers run as separate processes. The only state they share is the store, which a deployment backs with a service.

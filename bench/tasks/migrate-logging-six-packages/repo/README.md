# Shop services

Six independent packages, each with its own tests:

- billing: invoices, payments, credits and tax.
- catalog: products, prices and feeds.
- inventory: stock, receiving and counts.
- notify: messages, templates and delivery.
- search: indexing, queries and ranking.
- shipping: rates, labels and routes.

`obs/` is the structured logger. `legacy_log.py` is the old one, kept until nothing imports it; MIGRATING.md says how
to move a package off it.

Run one package's tests from this folder:

    python3 -m unittest discover -s billing/tests -t .

Standard library only, Python 3.9 or later.

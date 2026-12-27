# Tollbook

Tollbook draws up the invoices of Fennimore Desk, our help-desk software. It reads one file per account, the account's
journal of everything that was ordered, changed or cancelled, and works out each invoice from it. Nothing is stored in
between: the same journal gives the same invoice, today and in two years.

It needs Python 3.9 or later and nothing else.

```bash
python3 -m tollbook invoice data/accounts/brambleway-dental.json 5           # as JSON
python3 -m tollbook invoice data/accounts/brambleway-dental.json 5 --text    # as the customer sees it
python3 -m tollbook preview data/accounts/brambleway-dental.json 2026-11-20T10:00:00Z business 25
python3 -m unittest discover tests
```

| Where | What |
| :-- | :-- |
| `docs/billing-rules.md` | What an invoice must say. It is part of our contracts: where the code does something else, the code is wrong. |
| `docs/invoice-format.md` | The account file, the invoice, and the functions that other services call. |
| `docs/architecture.md` | Which module does what. |
| `docs/ledger-export.md` | The file for the finance system. |
| `docs/operations.md` | The nightly run, reminders, and what to do when something goes wrong. |
| `docs/decisions/` | Why some things are the way they are. |
| `data/` | The price list, the tax rates and the accounts. |
| `reports/` | What support passes on to us. |

# larkmoor-services

The five services behind the pages of Larkmoor Homes, a housing association with 3,100 homes.

| Service | What it does |
| :-- | :-- |
| [identity](services/identity/README.md) | Signing in, passwords, roles, API keys |
| [tenants](services/tenants/README.md) | The people who rent from us |
| [payments](services/payments/README.md) | Rent, refunds, bank details |
| [repairs](services/repairs/README.md) | Tickets, contractors, access codes |
| [documents](services/documents/README.md) | Contracts, letters, proofs |

`kit/` has what they share. [docs/architecture.md](docs/architecture.md) shows how it fits together, [docs/data-protection.md](docs/data-protection.md) what we may keep, and [docs/runbook.md](docs/runbook.md) what to do when something is down. The [audit standard](docs/audit-standard.md) and its [list of actions](docs/audit-actions.md) were agreed in June.

Python 3.9 or later, and nothing outside its standard library.

```bash
python3 -m unittest discover -s tests -t .
```

# Tradebook

The customer register of Brandsma Trade Supplies in Zwolle: some twelve branches, a few thousand customers, and one JSON file
that holds them. Clerks use it from the command line, and the invoicing program reads its export each night.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m tradebook --store data/customers.json find brouwer
python3 -m tradebook --store data/customers.json show ZW01045
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [customer-record.md](docs/customer-record.md) | The fields of a customer and what each may hold |
| [import-rules.md](docs/import-rules.md) | Reading files of customers: what is accepted and what isn't. Agreed, not built yet |
| [error-report.md](docs/error-report.md) | What an import reports, and the command. Agreed, not built yet |
| [data-files.md](docs/data-files.md) | The tables in data/ |
| [commands.md](docs/commands.md) | The commands there are today |
| [branches.md](docs/branches.md) | Branches and customer numbers |
| [credit.md](docs/credit.md) | Credit limits and terms of payment, for the people who grant them |
| [history.md](docs/history.md) | How we got here |

samples/ has files that branches sent us in the past months. [samples/README.md](samples/README.md) says where each is from.

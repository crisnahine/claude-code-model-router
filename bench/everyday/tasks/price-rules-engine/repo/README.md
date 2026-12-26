# counter

The order desk of Marlspit Trade Supply: prices orders, prints invoices and picking lists, keeps the stock file and
ages customer accounts. Python 3.9 or newer, standard library only.

    python3 -m unittest discover -s tests -t .        run the tests
    python3 -m counter quote examples/workshop.json   price an order
    python3 -m counter invoice examples/workshop.json 2026-0412

| Path | What it holds |
| :-- | :-- |
| `counter/` | The package. `counter/quoting.py` has `quote(order)`, which the web shop, the till and the invoices all call. |
| `data/catalog/` | What we sell, one CSV file per product family, with prices in pence. |
| `data/customers.csv` | Customer accounts, with their trade tier. |
| `data/stock.csv`, `data/bins.csv` | What is on the shelves, and where. |
| `docs/quote-format.md` | What `quote()` takes and gives from January 2027. |
| `docs/pricing/` | The pricing policy for 2027 and the documents that belong to it. |
| `docs/pricing-2026/` | The policy that `counter/quoting.py` follows today. |
| `docs/handbook/` | How the warehouse and the office work. |
| `examples/` | Orders to try. |

Amounts are whole pence everywhere in the code and in the data. `counter/money.py` turns them into text.

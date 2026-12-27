# Orderdesk

Orderdesk is what the four people at the order desk of Brackenhollow Roasters work with. Cafés, offices and shops ring up
or write a mail, and the desk enters the order, changes it until the van leaves, and prints the invoice.

It is plain Python (3.9 or later) with the standard library, and everything it knows is in the JSON files in `data/`.

```bash
python3 -m orderdesk place C-014 HARB-1000=6 FILT-250=2 --on 2026-11-20
python3 -m orderdesk change 20301 HARB-1000=12 --on 2026-11-21
python3 -m orderdesk show 20301
python3 -m orderdesk invoice 20301
python3 -m orderdesk orders --customer C-014
python3 -m orderdesk roast
python3 -m orderdesk month 2026-10
python3 -m unittest discover -s tests -t .
```

Each command takes `--data DIR` for another data folder. Try things out on a copy of `data/`.

## Where to look

- [CONTRIBUTING.md](CONTRIBUTING.md): how we change this program. Please read it first.
- [docs/commands.md](docs/commands.md): the commands of the desk.
- [docs/discounts.md](docs/discounts.md): what a line of an order costs, and which discount it gets.
- [docs/orders.md](docs/orders.md): the life of an order, from the call to the van.
- [docs/invoices.md](docs/invoices.md): coupon, delivery, VAT and the invoice.
- [docs/data-format.md](docs/data-format.md): the files in `data/`.
- [docs/decisions/](docs/decisions/): why some things are the way they are.

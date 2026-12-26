# Packroom

The program behind the packing tables of Hollenkamp Cycle Parts in Venlo. It works out what each carrier takes for an order,
offers the cheapest, writes the list that the driver signs and knows when the next van comes. Two people pack in summer,
five in the weeks before Christmas.

Python 3.9 or later and the standard library alone. There is nothing to install.

    python3 -m packroom carriers                             # who we ship with
    python3 -m packroom offers samples/orders-2026-11.json   # each order with its cheapest carrier
    python3 -m packroom offers samples/orders-2026-11.json --all
    python3 -m packroom quote ostrevin samples/orders-2026-11.json
    python3 -m packroom track "OV 4417 0098 21 3"            # whose parcel is this?
    python3 -m packroom pickup quickmere 2026-11-20T16:10    # which van does it catch?
    python3 -m packroom manifest halvorden samples/orders-2026-11.json

| Where | What |
| :-- | :-- |
| `packroom/carriers/` | One module for each carrier, and `base.py` with what they share |
| `packroom/quotes.py` | Quotes and offers: what a shipment costs, with whom |
| `packroom/parcels.py`, `orders.py` | Parcels, shipments and the orders they belong to |
| `packroom/fuel.py`, `remote.py`, `pickups.py`, `tracking.py` | Lookups that every carrier uses |
| `config/`, `data/` | What the office changes without a release |
| `docs/rate-cards/` | The rate cards, word for word as the carriers sent them |
| `docs/architecture.md` | How a quote comes about |

Tests: `python3 -m unittest discover -s tests -t .`

[CONTRIBUTING.md](CONTRIBUTING.md) has the house rules, and what a new carrier needs.

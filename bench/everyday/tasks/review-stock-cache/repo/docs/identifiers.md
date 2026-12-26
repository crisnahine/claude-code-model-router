# Identifiers

## SKUs

A SKU is one to five groups of capital letters and digits, joined by hyphens: `TARP-3X3`, `ROPE-60-DRY`, `STOVE-1`.
Case matters in the tables, and every SKU there is in capitals. The web API turns what a visitor types into capitals
before it asks for a level; no other part of the code changes a SKU.

A multi-pack has a SKU of its own, with the count in front of the SKU it packs: `2-TARP-3X3` is the pack of two
`TARP-3X3`, `6-PEG-ALU` the pack of six `PEG-ALU`. We buy multi-packs from the maker in a printed sleeve. They are counted
and sold as items in their own right, and have nothing to do with [kits](kits.md), which we pack ourselves.

## Warehouses

A warehouse code is three capital letters. A second or third building on the same site adds a hyphen and its number:

| Code | Place | Sells online |
| :-- | :-- | :-- |
| `HAL` | Halverby, main hall | Yes |
| `HAL-2` | Halverby, building 2 across the yard | Yes |
| `NOR` | Norrask | Yes |
| `NOR-2` | Norrask, the cold store for food and gas | No |
| `SHP` | Stock on the floor of the eleven shops, as one figure | No |

The list for an installation is in its settings, with the online warehouses in the order in which we like to ship from
them. `ALL` is reserved: it stands for all online warehouses together, in a network level, and is never the code of a
warehouse.

## Channels

A channel is where a sale happens. There are three, and a new one needs a release: `web`, `shop` and `marketplace`.

## Order numbers

An order number is `F` and eight digits. Stockroom treats it as text and never reads anything into it, except that it
refuses to reserve twice for one order number.

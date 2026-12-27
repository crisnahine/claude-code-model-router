# packlist

Prints what the night shift packs for the vans. The shops of Emberley Bakeries order by eight in the evening, the orders
of the day land in `data/orders/`, and at two in the morning the list hangs next to the rack.

```
$ node bin/packlist.js 2026-12-04 --tour 2
Packing list for Friday 4 December 2026

Tour 2

  Station kiosk
    Baguette                        36
    Plain roll                     230
    Butter croissant                75
    Cinnamon whirl                  18

  Larch Hill
    Rye loaf 1500 g                  6
    Plain roll                      50
    Butter croissant                25
    Hazelnut gateau, 12 slices       1

  On the van of tour 2
    Rye loaf 1500 g                  6
    Baguette                        36
    Plain roll                     280
    Butter croissant               100
    Cinnamon whirl                  18
    Hazelnut gateau, 12 slices       1
```

Every shop of a tour has its part, in the order in which the van gets to it. The last part says what has to be on the
van before it leaves, and the driver ticks it off.

## Use

```
node bin/packlist.js <date> [--tour <number>] [--json] [--data <folder>]
```

| Option | |
| :-- | :-- |
| `--tour <number>` | One tour alone. Without it the list has all of them. |
| `--json` | The same list as JSON, with all quantities in pieces. The office reads it into its invoices every morning. |
| `--data <folder>` | Another folder than `data/`. |

It needs Node 22 and nothing else. `npm test` runs the tests.

## Data

| File | |
| :-- | :-- |
| `data/products.json` | The products in the order in which they stand in the hall. `perTray` is how many pieces go on one tray. What travels in bags or boxes has none. |
| `data/shops.json` | The shops, each with its tour and its stop on that tour. |
| `data/orders/<date>.csv` | The orders for a day: shop, product, pieces. |

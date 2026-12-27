# How a quote comes about

1. The packer puts the order into boxes. The table's scale and its measuring frame give the weight and the outer sides of
   each one, and the shop adds the address, the value and what was booked. That is a file of orders.
2. `orders.read` turns each into an `Order` with its `Shipment`.
3. `quotes.offers` asks each carrier in `carriers.CARRIERS`. `Carrier.refusal` compares the shipment with the limits of the
   card. If nothing speaks against it, `Carrier.lines` works out the price.
4. The packer takes the first offer, or another one with a reason. In the evening `manifest.manifest` prints the list for
   the driver.

## A file of orders

A JSON list, with an object for each order. `samples/` has two.

| Field | What it holds |
| :-- | :-- |
| `order` | Our number, such as `H-48102` |
| `ship_date` | The day on which the van takes it |
| `to` | `name`, `street`, `postcode`, `town` and `country`, the last as its two letters |
| `parcels` | For each box `weight_g` and `sides_cm`, three whole numbers in any order |
| `options` | What the customer booked: `signature`, `saturday`, `insurance`. Can be missing |
| `contents` | What a carrier has to know: `battery` for loose lithium batteries, `battery-installed` for those built into a lamp or a motor, `aerosol`, `liquid`. Can be missing |
| `value` | What the goods are worth in euros, as a string |

The measuring frame rounds up to the centimetre. It has done so since a box that bulged was charged as one size larger.

## What a carrier module may do

It holds the numbers of one rate card and the rules that only this card has. It asks three modules for what changes in the
course of a year: `fuel.rate`, `remote.is_remote` and `pickups.settings`. They read their file on every call, since the
office changes the files while the program runs. A quote takes about two milliseconds that way, which nobody at a packing
table notices.

It prints nothing, reads no other file and knows no other carrier.

## Dates

`Shipment.ship_date` is the day on which the van takes the parcel. Rate cards, fuel percentages and holidays all go by this
day, never by the day of the order. In the last week of December orders for January are packed ahead, and they must get the
prices of January.

## What Packroom doesn't do

It doesn't book anything at the carriers. The packers do that in the carriers' own programs, and scan the parcel number into
the shop. We looked at the interfaces of two carriers in spring 2026 and left it at that: 90 parcels a day don't pay for it.

# Quotes and offers

`quotes.quote(code, shipment)` gives the quote of one carrier, or raises `Refused`. `quotes.offers(shipment)` gives the
quotes of all carriers that take it, the cheapest first. All prices are without VAT; the shop adds it.

## The lines of a quote

A quote has one line for each kind of charge, for the whole shipment. The codes are the same for all carriers, so the
office can compare an invoice with them line by line.

| Code | What it holds |
| :-- | :-- |
| `freight` | The price of carrying all parcels, after a reduction for several parcels if the card has one |
| `remote` | Delivery in a remote area |
| `bulky` | Parcels that are too long or too wide for the belt |
| `fuel` | The fuel surcharge |
| `signature` | Somebody signs for the parcel |
| `saturday` | Delivery on a Saturday |
| `insurance` | Insurance above what is included |

A line of 0.00 is left out by `quotes.quote`. So a line that is missing was free or not booked.

## When a carrier refuses

`Refused.reason` has the first of these that applies, in this order:

| Reason | When |
| :-- | :-- |
| `date` | The rate card doesn't hold on the day of collection |
| `country` | It doesn't go there |
| `option` | An option was booked that it doesn't have, or not in this country |
| `contents` | It doesn't carry something that is in the shipment |
| `weight` | A parcel is heavier on the scale than it takes |
| `size` | A parcel is longer than it takes, or longer and thicker together |
| `value` | Insurance was booked for more than it insures |

One parcel that is refused refuses the whole shipment. We don't split an order between carriers.

## How the office uses it

Every Tuesday Marit lays the invoices of the week before beside our quotes. She asks for the money back when a line is more
than two cents off, and it is worth the trouble: 412 euros in the third quarter of 2026. A quote that is wrong by a cent on
every parcel makes that comparison useless.

# Our carriers

Who we ship with, for the packers and the office. The prices are in the rate cards.

| Carrier | Code | Countries | Heaviest parcel | Good for | Rate card |
| :-- | :-- | :-- | --: | :-- | :-- |
| Halvorden Freight | `halvorden` | NL, BE, LU, DE | 400 kg | Frames, wheels in bulk, workshop stands on pallets | [2026](rate-cards/halvorden-2026.md) |
| Ostrevin | `ostrevin` | NL, BE, LU, DE, FR, DK, AT | 30 kg, FR 25 kg | Everything that leaves the Benelux | [2026](rate-cards/ostrevin-2026.md) |
| Quickmere | `quickmere` | NL, BE | 23 kg | Small orders, and Saturdays in the Netherlands | [2026](rate-cards/quickmere-2026.md) |
| Tarnfleet | `tarnfleet` | NL, BE, LU, DE, DK, FR, AT | 31.5 kg, DK 20 kg | From 11 January 2027: long parcels, several parcels to one address, Saturdays in Belgium | [2027](rate-cards/tarnfleet-2027.md) |

## Habits worth knowing

- **Halvorden** brings pallets back if nobody is there. Ring the customer before you book a delivery to a private address.
- **Ostrevin** measures every parcel on its belt. A box that bulges is charged by its bulge, so tape it flat. On two
  invoices this year the measured height was 4 cm above ours.
- **Quickmere** is the last van of the day. What misses Ostrevin at 16:45 and stays in the Benelux still goes out with it.

## When a carrier leaves

We keep its module as long as parcels of it are under way, because `packroom track` needs its number pattern. The last day
of its card goes in `valid_until`, and from then on nobody gets an offer with it.

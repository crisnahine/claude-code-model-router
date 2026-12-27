# Pricing

The price of a pitch for a day is made of lines, each in whole pence. Percentages are of the first line, and halves of a
penny go up.

| Line | Amount | Ledger code |
| :-- | :-- | :-- |
| Pitch | £6.50 a metre | 4000 |
| Corner pitch | 15% | 4010 |
| Weekend market (Saturday or Sunday) | 20% | 4020 |
| Long pitch discount, from 6 metres | -10% | 4090 |
| Power supply | £4.75 | 4200 |
| Food waste, for food traders | £3.20 | 4210 |

The price is fixed when the pitch is held. Moving a booking doesn't change it, also when the new pitch is longer. The
invoice then shows the difference on a line of its own, "Price agreed when booked" (4095), so that its lines add up.

## When a booking is cancelled

- A hold has no invoice, and nothing happens to money.
- An invoice that wasn't paid is written off.
- A paid invoice is refunded in full when the market day is at least 7 days away (`refund_days`). The refund itself is made
  at the card terminal by a clerk. The trader gets a notice.
- A paid invoice of a booking that is cancelled later than that is kept. The trader pays for the pitch.

When we close a market for a day, the office rings the traders and moves or cancels each booking. A cancellation from our
side is refunded by hand, whatever the date, and the invoice is then marked by the bookkeeper.

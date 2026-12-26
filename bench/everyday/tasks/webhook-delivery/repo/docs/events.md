# Events

An event says that something happened. `EventLog.record` adds it to the table `events` in the transaction of the change:

| Field | What it holds |
| :-- | :-- |
| `seq` | The order of the events: a number that only goes up. Numbers can be missing |
| `id` | `ev_000123` |
| `type` | One of the catalogue below |
| `subject` | The thing it is about, as `kind:ID` |
| `occurred_at` | When |
| `data` | An object, by type |

Events about one subject make sense in their order alone. The events of an invoice have the booking as their subject,
since that is what they are about for everybody but the bookkeeper: `invoice.paid` for `booking:BK-000123`.

## Internal fields

Some data is for us alone: who did it, what the office thinks of a trader, the ledger code of an invoice line. The names
of such fields begin with an underscore, and they can be anywhere in `data`: in an object, in an object inside it, in the
objects of a list. The audit log keeps them. **Nothing that leaves the company carries a field whose name begins with an
underscore.**

## Catalogue

| Type | Subject | When | In `data` |
| :-- | :-- | :-- | :-- |
| `booking.held` | booking | A pitch is kept for a trader | `booking`, `trader`, `held_until` |
| `booking.confirmed` | booking | The hold becomes a booking | `booking`, `trader` |
| `booking.moved` | booking | Another pitch or day | `booking`, `trader`, `from` |
| `booking.cancelled` | booking | A hold or a booking is given back | `booking`, `trader`, `reason`, `_staff_note` |
| `booking.expired` | booking | Nobody confirmed the hold in time | `booking`, `trader` |
| `invoice.issued` | booking | With the confirmation | `invoice` |
| `invoice.paid` | booking | A card payment went through | `invoice`, `payment` |
| `invoice.payment.failed` | booking | A card was refused | `invoice`, `failure` |
| `invoice.refunded` | booking | A paid booking was cancelled in time | `invoice`, `refund` |
| `invoice.written_off` | booking | An unpaid booking was cancelled | `invoice` |
| `market.closed` | market | A market won't trade on a day | `market`, `day`, `reason`, `bookings` |
| `trader.registered` | trader | A new trader | `trader` |
| `trader.flagged` | trader | The risk score reached 60 | `trader`, `score` |

All of them also carry `_actor`, the name of the caller, or `system` for a background job.

Two types are for our own readers and go to nobody outside, whatever they subscribed to: `trader.flagged`, since it is a
judgement about a person, and `invoice.written_off`, which is a matter of our books.

## Adding a type

Add it to `TYPES` in stallbook/events.py and to the table above. Fields can be added to `data` at any time. A field is
never renamed, and never changes its meaning: that needs a new type.

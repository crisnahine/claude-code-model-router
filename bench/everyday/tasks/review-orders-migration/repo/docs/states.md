# States of an order

| Old `status` | New `state` | What it means |
| :-- | :-- | :-- |
| `new` | `placed` | The customer ordered and hasn't paid |
| `paid` | `paid` | The money is in |
| `hold` | `on_hold` | A person has to look at it: a doubtful address, a payment under review |
| `picking` | `packing` | The warehouse is on it |
| `sent` | `shipped` | Handed to the carrier |
| `done` | `delivered` | The carrier says that it arrived |
| `void` | `cancelled` | Stopped without having been paid |
| `returned` | `refunded` | The customer got all of the money back |

A partial refund leaves the state as it is. It is possible wherever `refunded` is a possible next step.

## Allowed steps

| From | To |
| :-- | :-- |
| `placed` | `paid`, `on_hold`, `cancelled` |
| `paid` | `packing`, `on_hold`, `refunded` |
| `on_hold` | `paid`, `cancelled`, `refunded` |
| `packing` | `shipped`, `on_hold`, `refunded` |
| `shipped` | `delivered`, `refunded` |
| `delivered` | `refunded` |
| `cancelled`, `refunded` | none |

## The time of a step

Each step stores when it happened: today in `status_at`, in orders v2 in `state_changed_at`. The first is the time on the
wall of the shop, the second is a moment in UTC ([data-notes.md](data-notes.md), "Times"). They stand for the same
moment.

A bank transfer has 14 days. After that an order in `placed` is cancelled by a job. At any time some 400 orders are in
`on_hold`.

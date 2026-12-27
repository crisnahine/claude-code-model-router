# The file

One JSON file holds the hub. All times are local and written like `2026-11-03T14:50`.

| Part | What is in it |
| :-- | :-- |
| `arrivals` | number -> `from`, `due` (the timetable), `expected`, `status`: `under way` or `in` |
| `trains` | number -> `to`, `departs`, `arrives`, `units`, `kilos`, `sockets`, `fast`, `status`: `planned`, `gone` or `cancelled` |
| `customers` | code -> `name`, `class`: `express` or `standard`, `notices`: whether we write to them |
| `boxes` | number -> see below |
| `journal` | a list, the newest entry last ([journal.md](journal.md)) |
| `notices` | a list of what customers are told, the newest last ([journal.md](journal.md)). Another program sends them |

A box has

- `customer`, `feet`, `kilos`, `cooled` (true or false), `dangerous` (its class, or null) and `group` (or null),
- `arrival`: the number of the arrival that brings it,
- `to`: the place it goes to,
- `train`: the number of the train that it's booked on, or null,
- `status`: `booked`, `waiting` when it has no train, or `gone` when its train has left,
- `deliver_by`: when the customer wants it at that place, or null,
- `booked`: when the customer ordered the transport.

A box that is `booked` is always on a train that is `planned`.

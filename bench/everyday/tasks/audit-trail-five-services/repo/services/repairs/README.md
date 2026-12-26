# repairs

From the first call to the closed ticket.

A ticket goes `new`, `assigned`, `in_progress`, `fixed`, `closed`. The office can close one that nobody has started. A contractor's ticket goes back to `assigned` when the office gives it to someone else, and from `fixed` to `in_progress` when it wasn't fixed after all.

| Method | For whom |
| :-- | :-- |
| `open(caller, tenant_id, description, priority="normal", access_code=None)` | The tenant, or `repairs.manage`. The ticket's id |
| `ticket(caller, ticket_id)` | The tenant, the contractor who has it, or `repairs.manage` |
| `access_code(caller, ticket_id)` | The same |
| `add_note(caller, ticket_id, text)` | The same |
| `assign(caller, ticket_id, contractor_id)` | `repairs.manage` |
| `set_status(caller, ticket_id, status)` | `repairs.manage`, or the contractor who has it for `in_progress` and `fixed` |
| `close_stale(caller, days=30)` | `repairs.manage`: the nightly run. The ids |

- A new ticket that gets a contractor is `assigned` at once.
- The access code opens a door. It isn't in what `ticket` returns, and it is deleted when the ticket closes.

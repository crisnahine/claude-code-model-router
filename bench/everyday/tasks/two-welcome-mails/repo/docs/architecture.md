# The parts

| Module | What it does |
| :-- | :-- |
| `app.py` | `Postroom`: what the shop and the commands call. |
| `customers.py` | Who signed up, who opted out. |
| `mails.py` | Makes the mails: kind, text, end. |
| `queue.py` | The mails and their states in the database. |
| `worker.py` | Takes mails from the queue and hands them to the relay. |
| `relay.py` | Speaks Pennant's interface over a transport. |
| `history.py` | What was sent to whom, for the support team. |
| `reports.py` | Numbers for the shop's morning mail. |
| `db.py` | The SQLite file and its tables. |
| `cli.py` | The commands. |

## Time and network come from outside

`Postroom(path, clock, transport, worker="mail-1")` takes the path of its database file, and two things that a test or a
simulation can stand in for:

- `clock` has `now()`, the seconds since 1970 as a number, and `sleep(seconds)`. Nothing else in Postroom looks at the
  time or waits.
- `transport(method, path, headers, body)` makes one request to the relay and returns `(status, headers, body)`. The
  bodies are bytes. The header names in the answer are in lower case. It raises `TimeoutError` when there is no answer
  in time.

A process that starts makes a new `Postroom` on the same file. Nothing but the file goes from one to the next.

## What a Postroom can do

| Method | What it does |
| :-- | :-- |
| `sign_up(email, name)`, `close_account(email)`, `opt_out(email)` | Keep the customers. `sign_up` puts the welcome mail in the queue. |
| `order_shipped(email, order, parcel)`, `parcel_waiting(email, order)`, `password_link(email, link)`, `newsletter(subject, text)` | Put mails in the queue. |
| `work(seconds)` | Runs the worker for that long, by the clock. |
| `history(email)` | What Pennant has accepted for this address, the oldest first: a list of `{"kind", "sent_at", "relay_id"}`. The order goes by `sent_at`: Pennant's `accepted_at`, or the time at which Postroom heard of it. After a kill the two can be days apart, and the support team can live with either. |
| `waiting()` | The mails that have not come to an end: a list of `{"id", "kind", "email", "state", "tries", "due_at"}`. |
| `ended()` | How many mails ended in each state: `{"sent": 12, "buried": 1, "expired": 0, "skipped": 3}`. |
| `buried()` | The mails that were buried: a list of `{"id", "kind", "email", "reason"}`. |
| `trace(mail_id)` | The mail under `mail`, and under `relay` what Pennant accepted for it, as their list has it. |
| `report()` | The numbers of the last 24 hours. What was sent counts by its `sent_at`. |
| `tidy()` | Deletes what ended more than 90 days ago. |

# Operations

## The request log

`web/request_log.py` writes one JSON line for each request to the logger `alderwick.requests`: when, the method, the
route, the status, how long it took, the member and the headers. Support asks for the headers, since they tell which
version of which app somebody uses. The route is written as a pattern, such as `/calendar/{link}.ics`, and never as the
address that was asked for. The query and the body are not in it.

## Nightly jobs

`python3 -m alderwick.jobs.runner` runs at 03:20 and can be run again at any time.

| Job | What it does |
| :-- | :-- |
| `purge_sessions` | Deletes sessions that are long over |
| `reminders` | Mails everybody who has a booking today |
| `monthly_invoices` | On the first of a month, writes the invoices of the month before |

A job that fails is logged, and the others run all the same. The runner then ends with 1, and cron mails us.

## When a phone is lost

Ask the member to sign out everywhere from another device or, if they can't, to reset their password. Both turn out
whoever has the phone. For a member who isn't a member any more, deactivate them.

## The signing key

`ALDERWICK_SIGNING_KEY`, the same on every machine. A new key makes every link and access token worthless at once. The
apps refresh by themselves, but calendars stop until their owners fetch a new link, so warn the front desk.

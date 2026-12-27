# Alderwick

The server behind Alderwick's shared offices: members book meeting rooms by the hour, and pay at the end of the month
for what goes beyond their plan. It answers the web app and the phone app, which have repositories of their own.
Python 3.9 and SQLite, standard library only.

    python3 -m unittest                  all tests
    python3 -m alderwick.jobs.runner     the nightly jobs
    alderwick.web.wsgi:application       what the web server loads

`alderwick/` has the rules of the house, one module for each subject: rooms, bookings, allowances, invoices, members.
Below it are

- `auth/`: passwords, signed links and sessions
- `web/`: requests, routes and one module of handlers for each subject
- `jobs/`: what runs at night

What it is meant to do is written down in `docs/`: [sessions](docs/sessions.md), [security](docs/security.md),
[bookings](docs/bookings.md), [the API for clients](docs/clients.md), [conventions](docs/conventions.md) and
[operations](docs/operations.md).

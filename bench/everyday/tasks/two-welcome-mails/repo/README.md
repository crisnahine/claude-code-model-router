# Postroom

Postroom sends the mail of the Tansy & Rook plant shop: the welcome mail to a new customer, the note that a parcel is on
its way, the link for a new password, the newsletter. The shop calls it when something happened. It writes the mail into
a queue, and one worker hands the queue to our mail relay, Pennant.

It is Python 3.9 with the standard library, and one SQLite file.

```bash
python3 -m postroom sign-up jorun@example.org "Jorun Beck"
python3 -m postroom work
python3 -m postroom history jorun@example.org
python3 -m postroom waiting
python3 -m postroom buried
python3 -m unittest discover -s tests -t .
```

`postroom/config.py` lists the variables that it reads from the environment.

## Where to look

| Page | What it has |
| :-- | :-- |
| [docs/queue.md](docs/queue.md) | What the queue promises, and the states of a mail. |
| [docs/relay.md](docs/relay.md) | Pennant's interface, from their manual. |
| [docs/mails.md](docs/mails.md) | The kinds of mail and their own rules. |
| [docs/architecture.md](docs/architecture.md) | The parts, and how a test or a simulation drives the whole. |
| [docs/runbook.md](docs/runbook.md) | What to do when something is stuck. |
| [docs/decisions/](docs/decisions/) | Why things are as they are. |
| [support/](support/) | What customers wrote to us. |

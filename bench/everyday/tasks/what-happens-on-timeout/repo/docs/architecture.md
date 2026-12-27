# How it hangs together

A request comes in at `lido/web/server.py`, which is a thin WSGI layer. It hands an `App` a `Request` and gets a
`Response` back. In production gunicorn and the load balancer in front of it both wait 90 seconds for an answer,
longer than any request takes.

```
server.py -> App.handle -> web/router.py -> routes/*.py -> services/*.py -> payments/service.py -> providers.py
                 |                                               |
            web/errors.py                                      db.py
```

## The answer

Each answer has the same body: `{"message": {"key": ..., "text": ...}, "data": {...}}`. The clients act on the status
and the key. The text is there for people, in the language they asked for. A service that can't go on raises an
exception of `lido/errors.py`. `App.handle` catches it and asks `lido/web/errors.py` for the status and the key.

## Transactions

`with app.db.transaction() as tx:` commits at the end of the block and rolls back when an exception leaves it. Each
transaction takes a connection of its own from the pool. A transaction that starts while another one is open is
therefore independent of it: it commits when its own block ends, and what happens to the other one later doesn't touch
it. The payments rely on that. Whatever becomes of an order, the row that says that we asked a provider for money must
stay.

## Work for later

A service that wants something done later puts a row into `jobs` with the status `queued`. The runner looks for such
rows once a minute and gives each to the function that `lido/jobs/runner.py` names for its kind. Mails go the same
way, through the table `mails`, which a program of our mail host empties.

## Settings

`lido/config.py` reads `config/default.json` and lays the file of the environment over it, level by level. `LIDO_ENV`
names the environment. Secrets come from the environment variables that `config.py` lists, never from a file.

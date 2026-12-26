# Slipway

Slipway is the job book of the Hollin Reach Boatyard. It knows the boats that come in, the work on them, the parts on the shelves and the invoices. The office uses it through a web page, and a few scripts read from it: the screen in the shed, the calendar of the crane and the bookkeeper's export.

This repository has the server with its database and API, and the scripts that run on the same machine. The web page is a repository of its own.

## Start

Python 3.9 or later and its standard library are enough.

```bash
python3 -m slipway --db try.db load data/yard.json
python3 -m slipway --db try.db list jobs --sort due --filter status=open
python3 -m slipway --db try.db list parts --size 10 --filter short=1
python3 -m slipway --db try.db board
python3 -m slipway --db try.db serve --port 8077
```

`list` prints one page and, below it, the token with which `--after` prints the one after it.

`data/yard.json` is a backup of the yard's database with made-up names and numbers. `python3 -m slipway backup FILE` writes such a file.

## Pages

- [docs/lists.md](docs/lists.md): the lists, their order, and how to read them page by page
- [docs/api.md](docs/api.md): all addresses of the API
- [docs/yard.md](docs/yard.md): how the yard works, in the words that the code uses
- [CONTRIBUTING.md](CONTRIBUTING.md): how we work on the code

```
slipway/
  api.py        methods and paths, without HTTP
  server.py     the same over HTTP
  lists.py      what each list holds and by what it can be sorted and filtered
  paging.py     one page of a list
  tokens.py     the tokens between two pages
  jobs.py       what happens to a job
  billing.py    invoices
  money.py      cents, the rate of an hour, VAT
  db.py         the database file, backups
  walk.py       whole lists for our own scripts, page by page
  ical.py       the calendar of the crane
  screen.py     tables as text, the screen in the shed
  cli.py        the commands
```

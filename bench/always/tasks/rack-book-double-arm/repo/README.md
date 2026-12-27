# Rack book

The rack book of the Harrowgill steel store: which bundle of bars, tubes or sections lies on which arms of our cantilever racks. The crane drivers enter what they do at the terminal by the gate, and a screen on each row of racks shows what is where.

Python 3.9 or later is enough, there is nothing to install.

```bash
python3 -m rackbook --book try.json put B-1001 5200 1450 A1 3
python3 -m rackbook --book try.json show A1
python3 -m rackbook --book try.json free 4000
python3 -m rackbook --book try.json shift B-1001 A2 1
python3 -m rackbook --book try.json undo
python3 -m rackbook --book try.json run weekend.txt
```

Without `--book` the commands use `book.json` in the folder where you are.

- [docs/rack-book.md](docs/rack-book.md): the words, the rules, the commands and the file
- [docs/store.md](docs/store.md): the store and how the drivers work
- [CONTRIBUTING.md](CONTRIBUTING.md): how we work on the code

```
rackbook/
  book.py     the book: what lies where, and the commands that change it
  racks.py    the racks and their arms
  store.py    the file
  views.py    show, free, find and loads as text
  cli.py      the command line
```

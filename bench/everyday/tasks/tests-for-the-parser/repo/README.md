# Pigeonhole

The shared mailbox of Wrenfield Housing Co-operative. Residents write to repairs@, rents@ or office@, each matter becomes a
case with a number, and whoever is in the office that day finds it, answers it and closes it. About 340 homes, seven people
in the office, some 2,500 cases a year.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m pigeonhole list --status open
python3 -m pigeonhole find 'tag:heating -status:closed "no hot water"'
python3 -m pigeonhole show WH-1042
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [cases.md](docs/cases.md) | What a case is, its statuses and tags, and how a search looks at it |
| [search.md](docs/search.md) | What people can type into the search box |
| [mail-in.md](docs/mail-in.md) | How a mail becomes a case or joins one |
| [routing.md](docs/routing.md) | Which team gets a case |
| [answer-times.md](docs/answer-times.md) | How soon we answer, and how the days are counted |
| [replies.md](docs/replies.md) | The standard replies |
| [data-files.md](docs/data-files.md) | The files in data/ |

[CONTRIBUTING.md](CONTRIBUTING.md) is for whoever changes the code.

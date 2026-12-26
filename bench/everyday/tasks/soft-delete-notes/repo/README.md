# notebox

Shared notebooks for the four garden centres of Thistledown Nurseries: what was sown when, which supplier to ring, how to
bleed the boiler. A small web app talks to the API here, and cron runs the rest from the command line. The data is in one
SQLite file.

It needs Python 3.9 and nothing else.

```
python3 -m notebox --db notebox.db load samples/thistledown.json
python3 -m notebox --db notebox.db digest Greenhouse
python3 -m notebox --db notebox.db serve
curl -H 'X-Person: Ottilie' 'http://localhost:8420/search?q=boiler'
```

| Where | What |
| :-- | :-- |
| `notebox/api.py` | the routes, one function each ([docs/api.md](docs/api.md)) |
| `notebox/cli.py` | the commands ([docs/commands.md](docs/commands.md)) |
| `notebox/notes.py`, `notebooks.py`, `people.py` | the things themselves |
| `notebox/search.py`, `tags.py`, `links.py`, `reminders.py`, `activity.py` | what is found through notes |
| `notebox/digest.py`, `exporter.py`, `backup.py` | what leaves the program |
| `notebox/migrations/` | the schema, step by step ([docs/schema.md](docs/schema.md)) |
| `docs/design/` | why it is as it is |

[CONTRIBUTING.md](CONTRIBUTING.md) has the rules for changes. The tests run with `python3 -m unittest discover tests`.

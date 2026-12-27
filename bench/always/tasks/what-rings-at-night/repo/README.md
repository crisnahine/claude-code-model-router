# Coldwatch

Watches over the rooms of the cold store at Ellerquay fishing port. Every sensor sends a reading each minute, and Coldwatch compares it with
the rules in `alarms.ini`. By day it sends mails. At night it rings, when it has to.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m coldwatch check
python3 -m unittest discover -s tests -t .
```

| Page or file | What it holds |
| :-- | :-- |
| [at-night.md](docs/at-night.md) | What rings at night and who is called. Hangs in the duty room, beside the phone |
| [alarms-format.md](docs/alarms-format.md) | How `alarms.ini` is written and read |
| [writing.md](docs/writing.md) | How our pages are written |
| `alarms.ini` | The rules |
| `rooms.csv` | The register of the rooms |
| `people.csv` | Who is in which group |

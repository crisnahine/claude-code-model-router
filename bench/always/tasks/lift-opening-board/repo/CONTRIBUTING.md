# Working on fellboard

- Python 3.9 and the standard library.
- `area.py` and `log.py` read files and know nothing of rules. Rules go in a module of their own and work on what those two return.
- No rule reads the clock. The moment comes in as an argument; only `cli.py` may ask what time it is.
- `render.py` makes text, and only that. Whoever wants data gets it from `--json`.
- Each kind of entry stands in `KINDS` in `log.py`, with its sentence in `render.py`. `add`, `log` and the reader go by these.
- Errors that a person can make with a command are an `AreaError` or a `LogError`, end with exit code 1 and one line on stderr.

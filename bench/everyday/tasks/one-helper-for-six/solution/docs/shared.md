# Helpers in cairn/shared/

Look here before you write one more.

| Helper | Module | What it does |
| :-- | :-- | :-- |
| `long_date(day)` | `dates.py` | 7 March 2026 |
| `stamp(day)` | `dates.py` | The first second of a day as the feed and the sitemap want it, 2026-03-07T00:00:00Z |
| `kilometres(value)` | `numbers.py` | 12.4 km, and 12 km for a whole number |
| `duration(minutes)` | `numbers.py` | 3 h 20 min |
| `plural(count, word)` | `numbers.py` | 1 walk, 2 walks |
| `slug(text, limit=None)` | `slugs.py` | A title for an address or a file name, by the rules in [slugs.md](slugs.md) |

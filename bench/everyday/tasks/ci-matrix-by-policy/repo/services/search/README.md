# search

Finding a journey: from a few words and a date to the sailings and trains that fit. Tier 2. Owned by discovery.

- The index is built each night from the timetable and the prices. A bad one is replaced by the one from the day before.
- `relevance` runs last month's searches again and compares the order of the results with that of `main`. It isn't
  required: it is there to be read.
- `e2e` searches in all languages, since each has word endings of its own.

If the results are empty, the index is missing. If they are old, the nightly build failed.

# House rules

- Python 3.9 and the standard library. `psycopg2` is the one exception, and only `lido/db.py` may import it.
- Money is in whole cents, as an `int`. `lido/money.py` turns it into text, nothing else does.
- Nothing calls `time.time()` or `time.sleep()`. Take the clock of the app (`app.clock`), so a test can hold it.
- A route never builds an error answer by hand. It lets the exception go, and `lido/web/errors.py` finds the status and the
  message for it.
- A text that a customer reads has a key in `lido/i18n/en.json` and in `lido/i18n/nl.json`. A test compares the two.
- A setting has its value in `config/default.json`. The other files there hold only what differs in that environment.
- Every table has a column `status`, and `db/schema.sql` lists the values it can have. A new value goes there first.
- Tests use the fakes in `tests/fakes.py`. A test that opens a socket is a wrong test.

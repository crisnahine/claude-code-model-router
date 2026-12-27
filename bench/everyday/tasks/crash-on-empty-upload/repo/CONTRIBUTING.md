# Working on Meterhouse

## The code

- Python 3.9 and its standard library alone. The server in Pell has no other packages, and nobody wants to look after some.
- Lines can be long, up to 140 characters or so. A docstring says what isn't plain from the name; most functions need none.
- Every SQL statement is in `meterhouse/store.py`. The rest of the code calls its methods.
- Amounts are whole numbers from the moment they are read (`meterhouse/amounts.py`). There is no `float` anywhere.
- A request that we don't accept ends with `raise Refused(code, ...)`, and `App.handle` makes the answer. No handler builds an answer for an error itself. The codes are in `meterhouse/errors.py` and, for people outside, in `docs/errors.md`.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

`tests/support.py` makes a small world with two sites, their meters and three people. A test sends requests to `App.handle` as the server does and looks at the answer and at the store.

## A fix

A fix comes in one change with these two:

1. A test that fails without the fix. It goes into a new file in `tests/`, so that the tests which were there stay as they are.
2. One line in `CHANGELOG.md`, in the part `Unreleased` under `Fixed`. It says what was wrong for the people who use Meterhouse and ends with the number of the ticket in brackets, like the lines before it.

The number of the version changes with a release and not with a fix.

## Releases

Every second Tuesday. Ilse moves what is under `Unreleased` to a new heading with the version and the day, sets the number in `meterhouse/__init__.py`, and puts the code on the server after the night import has gone through.

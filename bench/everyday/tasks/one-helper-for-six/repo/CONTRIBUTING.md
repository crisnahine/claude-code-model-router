# Changing the code

Three people work on this in their free time, months apart. Write for the one who has forgotten everything.

- Python 3.9 and the standard library alone.
- One module for one part of the site. `cairn/load.py` alone reads data/, and `cairn/build.py` alone writes files.
- An address that has been on the site stays on the site. People print them, and the signs at two car parks carry them.
- What a page looks like and what the code does belong in docs/. If you change one, change the other.

## Shared helpers

What more than one module needs lives in `cairn/shared/`, one module for one subject. A helper there

- has a docstring that says what it gives back
- has a line of its own in the table of [docs/shared.md](docs/shared.md)
- has tests in `tests/test_shared_<module>.py`
- imports nothing from the rest of `cairn`.

When code moves there, tidy up where it came from: no function, constant or import stays behind that nothing uses any more.

## Tests

`python3 -m unittest discover -s tests -t .` runs all of them, in a second or two. `tests/helpers.py` makes walks and photos.
Tests write to a temporary folder and never to data/.

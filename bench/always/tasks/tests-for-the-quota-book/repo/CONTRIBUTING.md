# Working on Quotabook

There are two of us, and one is at sea every other week. Whoever is ashore has to find his way alone.

## Code

- Python 3.9, standard library alone.
- What the program promises is in docs/. If the code does something else, ask which of the two is wrong.
- Weights are whole kilograms. No floats, not even in between.
- No module asks for today's day. It comes in as an argument, and `cli.py` alone looks at the calendar.

## Tests

- We use `unittest`. `python3 -m unittest discover -s tests -t .` runs all tests.
- One file for one module: `tests/test_store.py` is for `quotabook/store.py`.
- Test what the page in docs/ says, through the names that it gives, and nothing that it calls open or doesn't speak of. How a
  module keeps its things inside may change any day.
- Write down the result that you expect as a number or a text. Don't work it out in the test with a copy of the code: that
  proves nothing.
- A limit needs two tests: the last value that is allowed, and the first that isn't. And when something is refused, look at
  what is in the book afterwards.
- Tests write to a temporary folder alone.

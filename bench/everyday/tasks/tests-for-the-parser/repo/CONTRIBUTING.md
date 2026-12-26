# Working on Pigeonhole

Two of us look after this beside our work in the office, so keep it small and plain.

## Code

- Python 3.9, standard library alone. The office machine is offline half of the time and has no packages on it.
- What the program promises to people is in docs/. When code and page differ, one of them has a fault: ask which.
- A name that starts with an underscore belongs to its module. Nobody else imports it, a test neither.
- No module reads the clock. The day comes in as an argument, and `cli.py` alone asks for today's.
- A line comes to an end before it leaves the screen, at some 130 characters.

## Tests

- `python3 -m unittest discover -s tests -t .` runs them all. We use `unittest`, not pytest.
- One file for one module: `tests/test_routing.py` is for `pigeonhole/routing.py`.
- A test goes through the names that a page in docs/ gives, and expects what the page says. What no page promises, such as
  the words of a message to the user, may change any day, so no test holds on to it.
- Write out what you expect. A test that works it out with the same code proves nothing.
- Where a rule has a limit, test the last value that is allowed and the first that isn't. Where it has an exception, test
  the exception too.
- `tests/helpers.py` makes cases. Tests write files in a temporary folder alone.

## Before you hand it over

Run the tests, read your own diff, and add a line to CHANGELOG.md if people in the office will notice the change. A change
to tests alone needs no line there.

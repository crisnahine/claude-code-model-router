# Working on Lanebook

- **Time comes in.** No module asks the system what time it is: use `app.clock()`, or take `now` as an argument. Measuring
  how long something takes is another matter, `time.monotonic` is fine for that.
- **Whatever talks to the outside comes in too.** The store, the probes and the opener for web requests are arguments, so
  that a test can bring its own. A test opens no connection and needs no file outside its temporary folder.
- **Errors for the caller** are `errors.ApiError`, with a code that stands in `docs/http-api.md`. Everything else is a fault
  of ours and becomes a 500 with no details in it.
- **Routes** are functions in `lanebook/http/routes_*.py`. They read the request and write the answer. What they decide lies
  in a module beside `app.py`, unless it's a line or two.
- **A changed route** goes into `docs/http-api.md`, where each route has all the status codes that it can answer with, and
  into `CHANGELOG.md`, under "Unreleased".
- **Python 3.9 and the standard library.** The servers in the pool halls are old, and nobody is there to install things.
- Tests are `unittest`. One file goes with one module or one route.

Run all tests before you hand something over: `python3 -m unittest discover -s tests -t .`

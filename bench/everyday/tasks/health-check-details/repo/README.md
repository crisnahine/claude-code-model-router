# Lanebook

The booking server of Merrowdale Baths: three pools, 16 lanes, some 2,300 swimmers a week. The web page, the kiosks in the
halls and the turnstiles all talk to it. It keeps the timetable, the bookings of lanes and the passes with ten visits.

Python 3.9 or later, SQLite and the standard library alone.

    python3 -m lanebook init                 # an empty database with the timetable of seed/
    python3 -m lanebook serve                # the API, on the port in config/lanebook.json
    python3 -m lanebook doctor               # asks each dependency once, one after the other
    python3 -m lanebook release http://127.0.0.1:8064     # waits until a new version is ready
    python3 -m lanebook day mill 2026-12-07  # who swims where

| Where | What |
| :-- | :-- |
| `lanebook/app.py` | The application: settings, store, clock and probes come in, `handle` answers a request |
| `lanebook/http/` | Router, authorisation and the routes |
| `lanebook/timetable.py`, `bookings.py`, `passes.py`, `prices.py` | What the baths do all day |
| `lanebook/probes.py` | One function for each thing that Lanebook depends on |
| `lanebook/release.py` | What a release does after the new version has started |
| `docs/http-api.md` | Every route |
| `docs/health.md` | The health check |
| `docs/operations.md` | Servers, releases, and what to do when something is down |

Tests: `python3 -m unittest discover -s tests -t .`

House rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

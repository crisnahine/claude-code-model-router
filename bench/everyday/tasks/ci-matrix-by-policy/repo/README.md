# Tarnholt service configuration

How the services of Tarnholt Lines are tested and deployed: ferries, trains and the people who book them. The code of the
services is in repositories of their own. This one has what the runner and the deploy tool read.

```
catalog.json       the facts on each service: language, tier, owner, data
teams.json         the teams and groups that deploy.json can name
services/<name>/   README.md, ci.json and deploy.json
ci/jobs.json       jobs that a service can take over as they are
docs/              the policy, the exceptions and the two formats
tools/             validate.py and plan.py
```

| Service | What it does |
| :-- | :-- |
| [booking](services/booking/README.md) | Seats, cabins and vehicles |
| [checkout](services/checkout/README.md) | Baskets and card payments |
| [depot](services/depot/README.md) | Gates and parking at the ferry ports |
| [ledger](services/ledger/README.md) | The books: every payment, refund and payout |
| [notices](services/notices/README.md) | Mail and text messages to passengers |
| [partner-api](services/partner-api/README.md) | What travel agents book through |
| [reports](services/reports/README.md) | Weekly and monthly figures |
| [search](services/search/README.md) | Finding a journey |
| [timetable](services/timetable/README.md) | Departures, for us and for the open feeds |

Before you open a pull request:

```bash
python3 tools/validate.py
python3 -m unittest discover tests
```

[CONTRIBUTING.md](CONTRIBUTING.md) has the rest.

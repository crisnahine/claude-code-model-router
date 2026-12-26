"""python3 -m stallbook <command>: serve, tick, nightly, seed, report, audit."""
import argparse
import json
import sys
from pathlib import Path

from stallbook import __version__, reports
from stallbook.app import App
from stallbook.config import from_environment
from stallbook.errors import AppError
from stallbook.http.server import serve


def _parser():
    parser = argparse.ArgumentParser(prog="stallbook", description="Bookings of market pitches.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="answer the HTTP API and run the background jobs")
    commands.add_parser("tick", help="run the background jobs once")
    commands.add_parser("nightly", help="run the clean-up")
    seed = commands.add_parser("seed", help="add the markets of a JSON file")
    seed.add_argument("file", type=Path)
    report = commands.add_parser("report", help="print a report as CSV")
    report.add_argument("name", choices=("occupancy", "takings", "unpaid"))
    report.add_argument("days", nargs="*", help="occupancy: a day. takings: the first and the last day")
    commands.add_parser("audit", help="check the chain of the audit log")
    return parser


def _seed(app, path):
    markets = json.loads(path.read_text(encoding="utf-8"))
    for market in markets:
        app.markets.create(**market)
    return len(markets)


def _report(app, name, days):
    if name == "occupancy" and len(days) == 1:
        return reports.occupancy(app, days[0])
    if name == "takings" and len(days) == 2:
        return reports.takings(app, days[0], days[1])
    if name == "unpaid" and not days:
        return reports.unpaid(app)
    raise SystemExit(f"stallbook: report {name} has the wrong number of days")


def main(argv=None):
    args = _parser().parse_args(argv)
    app = App(from_environment())
    try:
        if args.command == "serve":
            serve(app)
        elif args.command == "tick":
            app.tick()
        elif args.command == "nightly":
            print(json.dumps(app.nightly()))
        elif args.command == "seed":
            print(f"{_seed(app, args.file)} markets added")
        elif args.command == "report":
            sys.stdout.write(_report(app, args.name, args.days))
        elif args.command == "audit":
            broken = app.audit.verify()
            print("the chain is whole" if broken is None else f"the chain breaks at event {broken}")
            return 0 if broken is None else 1
    except AppError as why:
        print(f"stallbook: {why.message}", file=sys.stderr)
        return 1
    finally:
        app.close()
    return 0

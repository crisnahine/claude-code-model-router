import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from skibus import show
from skibus.timetable import Timetable

DATA = Path(__file__).resolve().parent.parent / "data"


def parser():
    top = argparse.ArgumentParser(prog="skibus", description="The ski buses of Tarnhorn.")
    top.add_argument("--data", default=DATA, metavar="DIR", help="where the timetable is (default: data/)")
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("stops", help="list the stops")
    after = commands.add_parser("next", help="the next departures from a stop")
    after.add_argument("stop")
    after.add_argument("--at", type=datetime.fromisoformat, metavar="TIME", help="a time instead of now")
    after.add_argument("--count", type=int, default=6, metavar="N", help="how many (default: 6)")
    after.add_argument("--json", action="store_true", help="as JSON, for the large screens")
    day = commands.add_parser("day", help="all departures from a stop on a day of service")
    day.add_argument("stop")
    day.add_argument("--date", type=date.fromisoformat, metavar="DAY", help="a day instead of today")
    day.add_argument("--json", action="store_true", help="as JSON, for the printer's")
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    timetable = Timetable.load(args.data)
    if args.command == "stops":
        print("\n".join(timetable.stops()))
        return 0
    if args.stop not in timetable.stops():
        print(f"skibus: there is no stop {args.stop!r}; `skibus stops` lists them", file=sys.stderr)
        return 2
    if args.command == "next":
        now = args.at or datetime.now().replace(second=0, microsecond=0)
        departures = timetable.after(args.stop, now, args.count)
        if args.json:
            print(show.for_screens(departures, stop=args.stop, at=now.isoformat(timespec="minutes")))
        else:
            print(show.as_lines(departures, now))
        return 0
    day = args.date or date.today()
    departures = timetable.departures(args.stop, day)
    print(show.as_json(departures, stop=args.stop, date=day.isoformat()) if args.json else show.as_poster(departures))
    return 0

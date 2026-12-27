import argparse
import sys
from pathlib import Path

from tideway import config
from tideway.dishes import listen
from tideway.errors import TidewayError
from tideway.service import Service
from tideway.station import Station


def main(argv, service=None, out=None):
    top = argparse.ArgumentParser(prog="tideway")
    commands = top.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("config")
    replay = commands.add_parser("replay")
    replay.add_argument("config")
    replay.add_argument("files", nargs="+")
    args, out = top.parse_args(argv), out or sys.stdout
    try:
        found = config.read(args.config)
        if args.command == "check":
            print(f"{args.config} is all right", file=out)
            return 0
        station = Station(service or Service(found["url"], found["key"]), **found["lanes"])
        for path in args.files:
            listen({path: Path(path).read_text().splitlines()}, station)
            station.lanes.flush()
        station.stop()
        for name, count in station.report().items():
            print(f"{name:<10} {count:>5}", file=out)
        return 1 if station.lanes.failed else 0
    except (TidewayError, OSError) as error:
        print(f"tideway: {error}", file=sys.stderr)
        return 1

"""`python3 -m slipway`: load and back up a database, look at lists, and write what the yard's scripts need."""
import argparse
import datetime
import json
import sys
from pathlib import Path

from slipway import __version__, db as database
from slipway import ical, screen
from slipway.api import Api
from slipway.errors import ApiError
from slipway.lists import LISTS


def parser():
    top = argparse.ArgumentParser(prog="slipway", description=__doc__)
    top.add_argument("--version", action="version", version=__version__)
    top.add_argument("--db", default="slipway.db", help="the database file (default: %(default)s)")
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("load", help="put a backup into a new database").add_argument("backup", type=Path)
    commands.add_parser("backup", help="write everything into a file").add_argument("backup", type=Path)
    listed = commands.add_parser("list", help="print one page of a list")
    listed.add_argument("name", choices=sorted(LISTS))
    listed.add_argument("--sort", help="such as due, or -due for falling order")
    listed.add_argument("--size", type=int, default=20)
    listed.add_argument("--after", help="the token below the page before")
    listed.add_argument("--filter", action="append", default=[], metavar="NAME=VALUE")
    commands.add_parser("board", help="print the jobs for the screen in the shed")
    commands.add_parser("calendar", help="write the calendar of the crane").add_argument("file", type=Path)
    commands.add_parser("serve", help="serve the API").add_argument("--port", type=int, default=8077)
    return top


def main(argv=None, clock=datetime.datetime.now, out=None):
    out = out or sys.stdout
    args = parser().parse_args(argv)
    db = database.connect(args.db)
    api = Api(db, clock)
    try:
        if args.command == "load":
            database.load(db, json.loads(args.backup.read_text(encoding="utf-8")))
        elif args.command == "backup":
            database.write(database.dump(db), args.backup)
        elif args.command == "list":
            params = dict(text.partition("=")[::2] for text in args.filter)
            params.update({key: value for key, value in (("sort", args.sort), ("size", args.size), ("after", args.after)) if value})
            page = api.get(args.name, params)
            out.write(screen.table(page["entries"]))
            print(f"\n{len(page['entries'])} of {page['total']}" + (f", next: {page['next']}" if page["next"] else ""), file=out)
        elif args.command == "board":
            out.write(screen.board(api.get))
        elif args.command == "calendar":
            args.file.write_bytes(ical.calendar(api.get, clock()).encode("utf-8"))
        elif args.command == "serve":
            from slipway.server import serve
            serve(api, args.port)
    except ApiError as error:
        print(f"slipway: {error.message}", file=sys.stderr)
        return 1
    finally:
        db.close()
    return 0

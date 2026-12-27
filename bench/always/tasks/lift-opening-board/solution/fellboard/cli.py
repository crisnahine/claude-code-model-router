import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from fellboard import opening, render, wind
from fellboard.area import Area, AreaError
from fellboard.log import KINDS, DayLog, LogError

DATA = Path(__file__).resolve().parent.parent / "data"


def parser():
    top = argparse.ArgumentParser(prog="fellboard", description="The board of the duty office.")
    top.add_argument("--data", default=DATA, metavar="DIR", help="where the area and the logs are (default: data/)")
    commands = top.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="write an entry in the log")
    add.add_argument("words", nargs="+", metavar="WORD", help=f"the kind ({', '.join(KINDS)}), what it is about, and its value")
    add.add_argument("--at", type=datetime.fromisoformat, metavar="TIME", help="when it was (default: now)")
    add.add_argument("--note", default="", help="something for people")
    log = commands.add_parser("log", help="show the log of a day")
    log.add_argument("--on", type=date.fromisoformat, metavar="DAY", help="the day (default: today)")
    now = commands.add_parser("wind", help="show what the gauges said last")
    now.add_argument("--at", type=datetime.fromisoformat, metavar="TIME", help="a moment (default: now)")
    board = commands.add_parser("opening", help="show what is open")
    board.add_argument("--at", type=datetime.fromisoformat, metavar="TIME", help="a moment (default: now)")
    changes = commands.add_parser("changes", help="show what opened and closed in the course of a day")
    changes.add_argument("--on", type=date.fromisoformat, metavar="DAY", help="the day (default: today)")
    for command in (board, changes):
        command.add_argument("--json", action="store_true", help="as JSON")
    return top


def answer(args):
    area = Area.load(args.data)
    log = DayLog(args.data, area)
    if args.command == "log":
        return render.log_text(area, log.read(args.on or date.today()), KINDS)
    if args.command == "changes":
        day = args.on or date.today()
        found = opening.changes(area, log.read(day), day)
        return json.dumps(found, indent=1) if args.json else render.changes_text(area, found)
    at = (args.at or datetime.now()).replace(second=0, microsecond=0)
    if args.command == "add":
        new = log.add(at, args.words, args.note)
        return render.log_text(area, [new], KINDS)
    if args.command == "opening":
        found = opening.board(area, log.read(at.date()), at)
        return json.dumps(found, indent=1, ensure_ascii=False) if args.json else render.board_text(area, found)
    return render.wind_text(wind.latest(area, log.read(at.date()), at), at)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        print(answer(args))
    except (AreaError, LogError) as error:
        print(f"fellboard: {error}", file=sys.stderr)
        return 1
    return 0

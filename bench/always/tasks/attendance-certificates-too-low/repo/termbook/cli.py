"""python3 -m termbook COMMAND. docs/commands.md lists them."""
import argparse
import sys
from pathlib import Path

from . import attendance, certificates, days, house, ics, pay, sheets
from .store import NotFound, School

DATA = Path(__file__).resolve().parent.parent / "data"


def _parser():
    parser = argparse.ArgumentParser(prog="termbook")
    parser.add_argument("--data", default=str(DATA), help="another folder with the files of docs/data.md")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, arguments in (("certificate", ["participant"]), ("attendance", ["course"]), ("lessons", ["course"]),
                            ("calendar", ["course"]), ("pay", ["teacher", "month"]), ("notice", ["building", "since"]),
                            ("openings", ["building", "first", "last"]), ("rooms", ["day"])):
        command = commands.add_parser(name)
        for argument in arguments:
            command.add_argument(argument)
    return parser


def _lines(school, args):
    if args.command == "certificate":
        return certificates.certificate(school, school.participant(args.participant))
    if args.command == "attendance":
        return attendance.table(school, school.course(args.course))
    if args.command == "lessons":
        return sheets.lines(school, school.course(args.course))
    if args.command == "calendar":
        return ics.lines(school, school.course(args.course))
    if args.command == "pay":
        return pay.lines(school, args.teacher, *days.month(args.month))
    if args.command == "notice":
        school.closures(args.building)
        return house.notice(school, args.building, days.day(args.since))
    if args.command == "openings":
        return house.openings(school, args.building, days.day(args.first), days.day(args.last))
    return house.rooms(school, days.day(args.day))


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        for line in _lines(School(args.data), args):
            print(line)
    except (NotFound, ValueError) as error:
        print(f"termbook: {error}", file=sys.stderr)
        return 1
    return 0

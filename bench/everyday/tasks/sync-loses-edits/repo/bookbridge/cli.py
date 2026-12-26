"""The command line: python3 -m bookbridge [--data FOLDER] <command>."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__, times
from .books import BookError, DeskBook, DeskFile, RoundsBook, RoundsFile, RoundsService
from .books.folder import write_json
from .sync import sync
from .tools import importer, lists, show, vcards


def _parser():
    parser = argparse.ArgumentParser(prog="bookbridge", description="The address books of Hollinbeck Farm Vets")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--data", default="data", help="folder with desk.json, rounds.json and state.json")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sync", help="bring both books to the same").add_argument(
        "--dry", action="store_true", help="show what it would do, and save nothing")
    commands.add_parser("show", help="find entries in both books").add_argument("text")
    add = commands.add_parser("add", help="a new entry at the desk")
    add.add_argument("name")
    for name in ("farm", "town", "notes"):
        add.add_argument(f"--{name}", default="")
    for name in ("phone", "email", "tag"):
        add.add_argument(f"--{name}", action="append", default=[], dest=f"{name}s")
    commands.add_parser("import", help="people from a CSV file into the desk's book").add_argument("file")
    commands.add_parser("vcards", help="the desk's book as vCards").add_argument("file")
    commands.add_parser("card", help="the on-call card")
    commands.add_parser("cuts", help="entries that don't fit on a phone")
    commands.add_parser("twins", help="entries that could be the same person")
    return parser


def _rounds(folder):
    """The phones' book: the server where one is set, and a file in the folder where not."""
    address = os.environ.get("BOOKBRIDGE_ROUNDS")
    if address:
        return RoundsService(address, os.environ.get("BOOKBRIDGE_KEY", ""))
    return RoundsFile(folder / "rounds.json")


def _in_memory(book, kind):
    copy = kind()
    copy.counter, copy.forgotten, copy.deleted = book.counter, book.forgotten, list(book.deleted)
    copy.entries = {entry_id: book.get(entry_id) for entry_id in book.entries}
    copy.open = set(book.open)
    return copy


def _sync(folder, desk, dry):
    rounds, path = _rounds(folder), folder / "state.json"
    if dry:
        if isinstance(rounds, RoundsService):
            raise ValueError("--dry works on files only: unset BOOKBRIDGE_ROUNDS")
        desk, rounds = _in_memory(desk, DeskBook), _in_memory(rounds, RoundsBook)
    state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    state, report = sync(desk, rounds, state)
    if dry:
        print("\n".join(report.lines))
    else:
        write_json(path, state)
        with open(folder / "sync.log", "a", encoding="utf-8") as fh:
            fh.write(f"{times.now():%Y-%m-%d %H:%M} {report}\n")
    print(report)


def _run(args):
    folder = Path(args.data)
    if not folder.is_dir():
        raise ValueError(f"no such folder: {folder}")
    desk = DeskFile(folder / "desk.json")
    if args.command == "sync":
        _sync(folder, desk, args.dry)
    elif args.command == "show":
        for title, book in (("desk", desk), ("phones", _rounds(folder))):
            found = show.find(book, args.text)
            print(f"-- {title}: {len(found)}")
            print("".join(show.page(entry) for entry in found), end="")
    elif args.command == "add":
        print(desk.add(name=args.name, farm=args.farm, town=args.town, notes=args.notes, phones=args.phones,
                       emails=args.emails, tags=args.tags)["id"])
    elif args.command == "import":
        people = importer.read(args.file)
        skipped = importer.bring_in(desk, people)
        print(f"{len(people) - len(skipped)} added")
        for line, name in skipped:
            print(f"line {line}: {name} is there already")
    elif args.command == "vcards":
        print(f"{vcards.write(desk, args.file)} cards")
    elif args.command == "card":
        print(lists.on_call_page(desk))
    elif args.command == "cuts":
        for entry, short in lists.cuts(desk, _rounds(folder)):
            print(f"{entry['id']}  {entry['fields']['name']}: {' and '.join(short)}")
    elif args.command == "twins":
        for first, second, why in lists.twins(desk):
            print(f"{first['id']} {first['fields']['name']} and {second['id']} {second['fields']['name']}: the same {why}")


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        _run(args)
    except (ValueError, OSError, BookError) as err:
        print(f"bookbridge: {err}", file=sys.stderr)
        return 1
    return 0

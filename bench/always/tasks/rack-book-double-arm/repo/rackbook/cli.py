"""The command line."""
import argparse
import sys
from functools import lru_cache
from pathlib import Path

from rackbook import racks, store, views
from rackbook.book import Refused


@lru_cache(maxsize=None)
def parser():
    """The commands. `run` reads its lines with it too."""
    top = argparse.ArgumentParser(prog="rackbook", description="Which bundle lies on which arms.")
    top.add_argument("--book", default="book.json", help="the file of the book")
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, about, **arguments):
        sub = commands.add_parser(name, help=about)
        for argument, kind in arguments.items():
            sub.add_argument(argument, type=kind)

    command("put", "lay a new bundle at a place", number=str, length=int, weight=int, rack=str, arm=int)
    command("take", "a bundle leaves the store", number=str)
    command("shift", "a bundle goes to another place", number=str, rack=str, arm=int)
    command("swap", "two bundles change places", number=str, other=str)
    command("undo", "take back the last command")
    command("show", "the arms of a rack", rack=str)
    command("free", "where a bundle of this length would fit", length=int)
    command("find", "where a bundle lies", number=str)
    command("loads", "the weight on each rack")
    command("run", "do the commands in a file, one a line", file=str)
    return top


def run(book, args):
    """(what to print, whether the book has changed)"""
    if args.command == "put":
        book.put(args.number, args.length, args.weight, args.rack, args.arm)
        return f"{args.number} lies on {book.where(args.number)}", True
    if args.command == "take":
        book.take(args.number)
        return f"{args.number} is out", True
    if args.command == "shift":
        book.shift(args.number, args.rack, args.arm)
        return f"{args.number} lies on {book.where(args.number)}", True
    if args.command == "swap":
        book.swap(args.number, args.other)
        return f"{args.number} lies on {book.where(args.number)}\n{args.other} lies on {book.where(args.other)}", True
    if args.command == "undo":
        return f"{book.undo()} taken back", True
    if args.command == "show":
        return views.show(book, args.rack), False
    if args.command == "free":
        return views.free(book, args.length), False
    if args.command == "find":
        return f"{args.number} lies on {book.where(args.number)}", False
    return views.loads(book), False


def run_file(book, file):
    """Do the commands in a file. Returns how many were refused."""
    refused, words = 0, parser()
    for n, line in enumerate(Path(file).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            print(run(book, words.parse_args(line.split()))[0])
        except Refused as reason:
            print(f"line {n}: Refused: {reason}", file=sys.stderr)
            refused += 1
    return refused


def main(argv):
    args = parser().parse_args(argv)
    book = store.load(args.book, racks.load())
    if args.command == "run":
        refused = run_file(book, args.file)
        store.save(args.book, book)
        return 1 if refused else 0
    try:
        text, changed = run(book, args)
    except Refused as reason:
        print(f"Refused: {reason}", file=sys.stderr)
        return 1
    if changed:
        store.save(args.book, book)
    print(text)
    return 0

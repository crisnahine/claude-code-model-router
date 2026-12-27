"""The command line. docs/commands.md lists the commands."""
import argparse
import datetime
import sys
from functools import lru_cache

from hub import desk, store, times, views
from hub.errors import Refused

READING = {"trains", "boxes", "journal"}


@lru_cache(maxsize=None)
def parser():
    top = argparse.ArgumentParser(prog="hub")
    top.add_argument("--file", default="hub.json")
    top.add_argument("--now", default=None)
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, *arguments):
        sub = commands.add_parser(name)
        for argument in arguments:
            sub.add_argument(argument)
        return sub

    command("trains")
    command("boxes", "train")
    command("book", "box", "train")
    command("in", "arrival", "time")
    command("gone", "train")
    command("journal")
    return top


def run(state, args, now):
    """Do a command. Returns what to print."""
    if args.command == "trains":
        return views.trains(state)
    if args.command == "boxes":
        return views.boxes(state, args.train)
    if args.command == "journal":
        return views.journal(state)
    if args.command == "book":
        return "\n".join(f"{number} is on {args.train}" for number in desk.book(state, args.box, args.train, now))
    if args.command == "in":
        desk.arrived(state, args.arrival, args.time, now)
        return f"{args.arrival} is in"
    desk.gone(state, args.train, now)
    return f"{args.train} is gone"


def main(argv):
    args = parser().parse_args(argv)
    try:
        now = times.write(times.parse(args.now) if args.now else datetime.datetime.now())
        state = store.load(args.file)
        text = run(state, args, now)
    except Refused as reason:
        print(f"Refused: {reason}", file=sys.stderr)
        return 1
    if args.command not in READING:
        store.save(args.file, state)
    print(text)
    return 0

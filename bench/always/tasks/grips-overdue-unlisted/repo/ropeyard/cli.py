import argparse
import sys
from pathlib import Path

from ropeyard import times
from ropeyard.book import Book
from ropeyard.due import due
from ropeyard.errors import BookError
from ropeyard.times import hours

BOOK = Path(__file__).resolve().parent.parent / "data"
ALWAYS = "9999-12-31T23:59"


def parser():
    top = argparse.ArgumentParser(prog="ropeyard", description="The maintenance book of the lifts at Kettlefell.")
    top.add_argument("--book", default=BOOK, metavar="DIR", help="the folder with the book (default: data/)")
    commands = top.add_subparsers(dest="command", required=True)
    listed = commands.add_parser("due", help="what is due for its test")
    listed.add_argument("--within", type=int, default=50, metavar="HOURS", help="also what will be in so many hours (default: 50)")
    card = commands.add_parser("card", help="all about one part")
    card.add_argument("part")
    summed = commands.add_parser("hours", help="how long each lift ran")
    for command in (listed, card, summed):
        command.add_argument("--on", metavar="DAY", help="at the end of that day (default: now)")
    enter = commands.add_parser("enter", help="enter something in the journal")
    kinds = enter.add_subparsers(dest="kind", required=True)
    for kind, names in (("run", ["lift", "hours"]), ("fitted", ["part", "lift"]), ("removed", ["part"]), ("tested", ["part", "result"]),
                        ("void", ["entry"]), ("note", ["text"])):
        one = kinds.add_parser(kind)
        for name in names:
            one.add_argument(name, **({"choices": ["pass", "fail"]} if name == "result" else {"type": int} if name == "entry" else {}))
        one.add_argument("--at", metavar="TIME", help="when it happened (default: now)")
        one.add_argument("--by", default="office", metavar="NAME", help="who says so")
    commands.add_parser("close-month", help="write the snapshot of a month").add_argument("month")
    return top


def answer(book, args):
    if args.command == "enter":
        return f"entered as {book.enter(entry_from(args))}"
    if args.command == "close-month":
        book.close_month(args.month)
        return f"closed {args.month}"
    until = times.end_of(args.on) if args.on else ALWAYS
    if args.command == "due":
        return "\n".join(due_line(book, one) for one in due(book, book.state(until), args.within * 60)) or "Nothing is due"
    if args.command == "card":
        return card_text(book, args.part, until)
    ran = book.state(until).lifts
    return "\n".join(f"{lift['name']:<14} {hours(ran.get(name, 0))} h" for name, lift in book.lifts.items())


def entry_from(args):
    entry = {"at": times.moment(args.at) if args.at else times.now(), "entered": times.now(), "by": args.by, "kind": args.kind}
    if args.kind == "run":
        return {**entry, "lift": args.lift, "minutes": times.minutes(args.hours)}
    return {**entry, **{name: getattr(args, name) for name in ("part", "lift", "result", "entry", "text") if hasattr(args, name)}}


def due_line(book, one):
    start = f"{one.part:<6} {one.kind:<7} {book.lifts[one.lift]['name']:<14} "
    if one.failed:
        return start + f"failed its test on {one.failed}"
    return start + f"{hours(one.since_test)} h since the test, " + (f"{hours(-one.left)} h over" if one.left < 0 else f"{hours(one.left)} h left")


def card_text(book, name, until):
    if name not in book.parts:
        raise BookError(f"there is no part {name!r}")
    lines = []
    for entry in book.history(name, until):
        what = {"fitted": lambda: f"fitted on {book.lifts[entry['lift']]['name']}", "removed": lambda: "removed",
                "tested": lambda: f"tested, {entry['result']}"}[entry["kind"]]()
        late = f" (entered {entry['entered'][:10]})" if entry["entered"][:10] != entry["at"][:10] else ""
        lines.append(f"{entry['at'].replace('T', ' ')}  {what}{late}")
    part = book.state(until).part(name)
    place = f"on {book.lifts[part['lift']]['name']}" if part["lift"] else "in the store"
    failed = f", failed its test on {part['failed']}" if part["failed"] else ""
    lines.append(f"{name} is {place}, {hours(part['since_test'])} h since the test, {hours(part['total'])} h in all{failed}")
    return "\n".join(lines)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        print(answer(Book(args.book), args))
    except BookError as error:
        print(f"ropeyard: {error}", file=sys.stderr)
        return 1
    return 0

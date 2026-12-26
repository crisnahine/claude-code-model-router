"""The commands. `python3 -m pigeonhole --help` lists them."""
import argparse
import datetime
import sys
from pathlib import Path

from pigeonhole import case as cases
from pigeonhole import export, mailin, match, query, replies, reports, routing, workdays
from pigeonhole.store import Store

DATA = Path(__file__).resolve().parent.parent / "data"


def line(case):
    tags = f"  [{' '.join(case.tags)}]" if case.tags else ""
    return f"{case.number}  {case.received:%Y-%m-%d}  {case.status:<7}  {case.team:<7}  {case.subject}{tags}"


def page(case):
    out = [f"{case.number}  {case.subject}", f"{case.sender} <{case.address}> to {case.mailbox}",
           f"{case.status}, {case.team}" + (f", {' '.join(case.tags)}" if case.tags else "")]
    for message in case.messages:
        out += ["", f"{message.at:%Y-%m-%d %H:%M}  {message.kind} by {message.by}", message.text]
    return "\n".join(out)


def arguments():
    parser = argparse.ArgumentParser(prog="pigeonhole", description="The shared mailbox.")
    parser.add_argument("--store", default=str(DATA / "cases.json"))
    parser.add_argument("--today", type=datetime.date.fromisoformat, help="for trying things out")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="all cases")
    listing.add_argument("--status", choices=cases.STATUSES)
    commands.add_parser("show", help="one case with all that was said").add_argument("number")
    commands.add_parser("find", help="search, as docs/search.md says").add_argument("text")
    commands.add_parser("take", help="put a mail into the store").add_argument("file")
    reply = commands.add_parser("reply", help="a standard reply, filled in")
    reply.add_argument("number")
    reply.add_argument("name")
    commands.add_parser("overdue", help="cases that should have had an answer")
    commands.add_parser("month", help="numbers for a month").add_argument("month")
    commands.add_parser("export", help="the list for the board, as CSV")
    commands.add_parser("check", help="look for cases with something wrong in them")
    return parser


def run(options, out):
    store = Store.load(options.store)
    rules, off = routing.load(DATA / "routing.json"), workdays.holidays(DATA / "holidays.json")
    if options.command == "list":
        out += [line(case) for case in store if options.status in (None, case.status)]
    elif options.command == "find":
        try:
            wanted = query.parse(options.text)
        except query.QueryError as error:
            out += [options.text, " " * error.position + "^", str(error)]
            return 2
        out += [line(case) for case in match.find(store, wanted)] or ["Nothing found."]
    elif options.command == "take":
        now = datetime.datetime.combine(options.today, datetime.time(12)) if options.today else datetime.datetime.now()
        case = mailin.take(store, Path(options.file).read_bytes(), now.replace(second=0, microsecond=0), rules)
        if case is None:
            out.append("Passed over.")
        else:
            store.save()
            out.append(line(case))
    elif options.command in ("show", "reply"):
        case = store.get(options.number)
        if case is None:
            out.append(f"There is no {options.number}.")
            return 1
        if options.command == "show":
            out.append(page(case))
        else:
            due = workdays.answer_by(case.received, case.team, off, routing.urgent(rules, case))
            out.append(replies.draft(DATA / "templates", options.name, case, due))
    elif options.command == "overdue":
        today = options.today or datetime.date.today()
        out += [f"{due}  {line(case)}" for due, case in reports.overdue(store, today, off, rules)]
    elif options.command == "month":
        out.append(reports.as_text(reports.month(store, options.month, off, rules)))
    elif options.command == "export":
        out.append(export.as_csv(store))
    else:
        out += [f"{case.number}: {problem}" for case in store for problem in cases.problems(case)]
    return 0


def main(argv=None):
    out = []
    try:
        code = run(arguments().parse_args(argv), out)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    if out:
        print("\n".join(out))
    return code

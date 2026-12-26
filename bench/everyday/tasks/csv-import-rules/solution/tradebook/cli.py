"""python3 -m tradebook: docs/commands.md describes the commands."""
import argparse
import json
import os
import sys
from datetime import date

from tradebook import export, importer, labels, money, record, refs, report, search, stats
from tradebook.store import Store


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is no date like 2026-03-07") from None


def _parser():
    parser = argparse.ArgumentParser(prog="tradebook", description="The customer register.")
    parser.add_argument("--store", default=os.environ.get("TRADEBOOK_STORE", "customers.json"), help="the file of the register")
    parser.add_argument("--today", type=_day, default=date.today(), help="the date that counts as today")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show", help="one customer").add_argument("ref")
    commands.add_parser("find", help="customers with a text in them").add_argument("text")
    commands.add_parser("new-ref", help="the next number of a branch").add_argument("branch")
    close = commands.add_parser("close", help="close an account")
    close.add_argument("ref")
    close.add_argument("day", type=_day)
    take_in = commands.add_parser("import", help="customers from a branch's file")
    take_in.add_argument("file")
    take_in.add_argument("--report", metavar="FILE", help="write the problems to this file")
    take_in.add_argument("--dry-run", action="store_true", help="do everything but save")
    commands.add_parser("export", help="the file for the invoicing program").add_argument("file")
    commands.add_parser("labels", help="address labels of a country").add_argument("country")
    commands.add_parser("stats", help="customers by branch and country")
    return parser


def _get(store, ref):
    found = store.get(ref.upper())
    if found is None:
        raise ValueError(f"no customer {ref}")
    return found


def show(store, args):
    for field, value in _get(store, args.ref).items():
        print(f"{field:<16}{money.text(value) if field == 'credit_limit' else value}".rstrip())


def find(store, args):
    for hit in search.find(store, args.text):
        closed = "  closed" if record.is_closed(hit, args.today) else ""
        print(f"{hit['ref']}  {hit['name']}, {hit['city']} ({hit['country']}){closed}")


def new_ref(store, args):
    print(refs.next_ref(store, args.branch.upper()))


def close(store, args):
    customer = _get(store, args.ref)
    if args.day.isoformat() < customer["customer_since"]:
        raise ValueError(f"{customer['ref']} is a customer since {customer['customer_since']} only")
    customer.update(closed_on=args.day.isoformat(), updated_on=args.today.isoformat())
    store.put(customer)
    store.save()


def import_file(store, args):
    """0 when every row went in, 1 when some were rejected and 2 when the file was refused."""
    with open(args.file, "rb") as file:
        result = importer.import_file(file.read(), store, args.today)
    if args.report:
        report.write(result["problems"], args.report)
    if result["status"] == "imported" and not args.dry_run:
        store.save()
    severities = [problem["severity"] for problem in result["problems"]]
    print(json.dumps({
        "status": result["status"], "rows": result["rows"], "created": len(result["created"]),
        "updated": len(result["updated"]), "unchanged": len(result["unchanged"]), "rejected": result["rejected"],
        "errors": severities.count("error"), "warnings": severities.count("warning")}))
    return 2 if result["status"] == "refused" else 1 if result["rejected"] else 0


def export_file(store, args):
    print(f"{export.write(store, args.file, args.today)} customers written")


def print_labels(store, args):
    print("\n\n".join("\n".join(lines) for lines in labels.for_country(store, args.country.upper(), args.today)))


def print_stats(store, args):
    print("\n".join(stats.lines(store, args.today)))


COMMANDS = {"show": show, "find": find, "new-ref": new_ref, "close": close, "import": import_file, "export": export_file,
            "labels": print_labels, "stats": print_stats}


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        return COMMANDS[args.command](Store.load(args.store), args) or 0
    except (ValueError, OSError) as why:
        print(f"tradebook: {why}", file=sys.stderr)
        return 1

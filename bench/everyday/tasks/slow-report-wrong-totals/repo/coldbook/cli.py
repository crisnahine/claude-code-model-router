"""The command line: python3 -m coldbook <report> ..., with --store for where the rows are."""
import argparse
import json
import sys
import time
from pathlib import Path

from . import __version__, corrections, schema, serve
from .backends import open_backend
from .backends.folder import write_table
from .reports import dock, invoice, month, ratecard, stock, temps
from .store import Store


def _parser():
    parser = argparse.ArgumentParser(prog="coldbook", description="Office reports of Quillmere Cold Stores")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--store", default="data", help="address of the table service, or a folder with a copy of it")
    parser.add_argument("--json", action="store_true", help="print the data in place of a page")
    parser.add_argument("--calls", action="store_true", help="say on stderr how many calls to the store it took")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, text, *arguments):
        sub = commands.add_parser(name, help=text)
        for argument in arguments:
            sub.add_argument(argument)
        return sub

    command("month", "the month report", "month")
    command("invoice", "one customer's invoice", "customer", "month")
    command("dock", "the dock sheet of a site for a day", "site", "day")
    command("stock", "what was in the stores on an evening", "day")
    command("temps", "chambers out of their range on a day", "day")
    command("rates", "the rate card on a day", "day").add_argument("customer", nargs="?")
    fix = command("correct", "change a column of a row", "table", "row", "column", "value")
    fix.add_argument("--by", required=True, help="your initials, for the audit table")
    command("copy", "write a copy of the store to a folder", "folder")
    web = commands.add_parser("serve", help="the office pages, from one process that runs all day")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=8036)
    return parser


def _show(args, module, found):
    print(json.dumps(found, indent=1, ensure_ascii=False) if args.json else module.page(found), end="\n" if args.json else "")
    return 0


def _run(args, store):
    if args.command == "month":
        return _show(args, month, month.build(store, args.month))
    if args.command == "invoice":
        found = invoice.build(store, args.customer, args.month)
        if found is None:
            raise ValueError(f"{args.customer} has nothing to pay for {args.month}")
        return _show(args, invoice, found)
    if args.command == "dock":
        return _show(args, dock, dock.build(store, args.site, args.day))
    if args.command == "stock":
        return _show(args, stock, stock.build(store, args.day))
    if args.command == "temps":
        return _show(args, temps, temps.build(store, args.day))
    if args.command == "rates":
        return _show(args, ratecard, ratecard.build(store, args.day, args.customer))
    if args.command == "correct":
        kind = schema.columns(args.table).get(args.column)
        value = None if args.value == "" else int(args.value) if kind == schema.NUMBER else args.value
        print(corrections.correct(store, args.table, args.row, {args.column: value}, args.by))
        return 0
    if args.command == "copy":
        Path(args.folder).mkdir(parents=True, exist_ok=True)
        for table in schema.TABLES:
            write_table(args.folder, table, store.scan(table, "id"))
        return 0
    print(f"Pages at http://{args.host}:{args.port}/", file=sys.stderr)
    serve.run(store, args.host, args.port)
    return 0


def main(argv=None):
    args = _parser().parse_args(argv)
    start = time.perf_counter()
    try:
        store = Store(open_backend(args.store))
        code = _run(args, store)
    except (ValueError, KeyError) as err:
        print(f"coldbook: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    if args.calls:
        print(f"{store.backend.calls} calls to the store, {time.perf_counter() - start:.1f} s", file=sys.stderr)
    return code

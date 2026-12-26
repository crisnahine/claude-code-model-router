"""python3 -m tollbook: draws up invoices and what goes with them. Each command prints to stdout.

  invoice FILE NUMBER [--text]        the invoice for a period of the account, as JSON or as the e-mail's text
  preview FILE MOMENT PLAN SEATS      what a change at a UTC moment would cost
  ledger FILE... --up-to N            the postings of the first N invoices of each account
  mrr DAY                             monthly recurring revenue of all of data/accounts/ on a day
  reminders ISSUED CENTS              when we'd remind of an unpaid invoice
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import List

from tollbook import dunning, invoicing, ledger, preview, render, revenue
from tollbook.catalog import Catalog
from tollbook.config import accounts_folder
from tollbook.errors import BillingError
from tollbook.journal import read
from tollbook.money import plain


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tollbook", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("invoice")
    one.add_argument("file", type=Path)
    one.add_argument("number", type=int)
    one.add_argument("--text", action="store_true")
    look = commands.add_parser("preview")
    look.add_argument("file", type=Path)
    look.add_argument("moment")
    look.add_argument("plan")
    look.add_argument("seats", type=int)
    books = commands.add_parser("ledger")
    books.add_argument("files", type=Path, nargs="+")
    books.add_argument("--up-to", type=int, required=True)
    board = commands.add_parser("mrr")
    board.add_argument("day", type=dt.date.fromisoformat)
    late = commands.add_parser("reminders")
    late.add_argument("issued", type=dt.date.fromisoformat)
    late.add_argument("cents", type=int)
    return parser


def _run(args: argparse.Namespace) -> str:
    if args.command == "reminders":
        return "".join(f"{r.day} {r.kind}\n" for r in dunning.schedule(args.issued, args.cents))
    catalog = Catalog.load()
    if args.command == "invoice":
        raw = read(args.file)
        invoice = invoicing.build(raw, args.number, catalog)
        if invoice is None:
            return "" if args.text else "null\n"
        if args.text:
            return render.text(invoice, raw.get("name", raw["account"]), raw["tax_region"], catalog)
        return json.dumps(invoice, indent=2) + "\n"
    if args.command == "preview":
        return json.dumps(preview.change(read(args.file), args.moment, args.plan, args.seats, catalog), indent=2) + "\n"
    if args.command == "ledger":
        raws = [read(path) for path in args.files]
        invoices = [i for raw in raws for i in invoicing.build_all(raw, args.up_to, catalog)]
        return ledger.export(invoices, {raw["account"]: raw.get("cost_centres", {}) for raw in raws}, catalog)
    raws = [read(path) for path in sorted(accounts_folder().glob("*.json"))]
    found = revenue.by_plan(raws, args.day, catalog)
    return "".join(f"{currency} {plan} {plain(cents)}\n" for currency, plans in found.items()
                   for plan, cents in plans.items())


def main(argv: List[str]) -> int:
    args = _parser().parse_args(argv)
    try:
        sys.stdout.write(_run(args))
    except BillingError as error:
        print(f"tollbook: {error}", file=sys.stderr)
        return 1
    return 0

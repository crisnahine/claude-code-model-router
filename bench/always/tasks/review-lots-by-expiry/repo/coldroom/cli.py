"""The command line, which the desks' screens call as well."""
import argparse
import datetime
import sys

from coldroom import allocation, days, db as database, picking, reports, shipping, stock
from coldroom.errors import Refused
from coldroom.jobs import replenish, sweep, tidy
from coldroom.trace import trace

NIGHT = [("sweep", sweep), ("replenish", replenish), ("tidy", tidy)]


def parser():
    top = argparse.ArgumentParser(prog="coldroom")
    top.add_argument("--db", default="coldroom.db")
    top.add_argument("--today", type=days.checked, default=datetime.date.today().isoformat())
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, **arguments):
        sub = commands.add_parser(name)
        for argument, kind in arguments.items():
            sub.add_argument(argument, type=kind)
        return sub

    command("migrate")
    command("receive", sku=str, place=str, quantity=int, lot=str).add_argument("--expires", type=days.checked)
    command("hold", pallet=int, reason=str)
    command("move", pallet=int, place=str)
    command("recount", pallet=int, counted=int)
    command("reserve", order=int)
    command("cancel", order=int)
    command("picklist", order=int)
    command("pick", order=int, line=int, pallet=int, cartons=int)
    command("note", order=int)
    command("send", order=int)
    command("trace", lot=str)
    command("expiring", days=int)
    command("halls")
    command("night")
    return top


def run(db, args):
    """What to print."""
    what = args.command
    if what == "migrate":
        return "\n".join(database.migrate(db)) or "nothing to do"
    if what == "receive":
        return f"pallet {stock.receive(db, args.sku, args.place, args.quantity, args.today, args.lot, args.expires)}"
    if what == "hold":
        return f"pallet {args.pallet} is on hold: {stock.hold(db, args.pallet, args.reason)}"
    if what == "move":
        stock.move(db, args.pallet, args.place)
        return f"pallet {args.pallet} is at {args.place}"
    if what == "recount":
        stock.recount(db, args.pallet, args.counted)
        return f"pallet {args.pallet} has {args.counted} cartons"
    if what == "reserve":
        allocation.reserve(db, args.order)
        return f"order {args.order} is reserved"
    if what == "cancel":
        allocation.cancel(db, args.order)
        return f"order {args.order} is cancelled"
    if what == "picklist":
        return table(picking.pick_list(db, args.order))
    if what == "pick":
        picking.pick(db, args.order, args.line, args.pallet, args.cartons)
        return "picked"
    if what == "note":
        return shipping.delivery_note(db, args.order)
    if what == "send":
        shipping.send(db, args.order)
        return f"order {args.order} is sent"
    if what == "trace":
        return table(trace(db, args.lot))
    if what == "expiring":
        return table(reports.expiring(db, args.today, args.days))
    if what == "halls":
        return table(reports.halls(db))
    return "\n".join(f"{name}: {', '.join(map(str, job.run(db, args.today))) or 'nothing'}" for name, job in NIGHT)


def table(rows):
    return "\n".join("  ".join("" if cell is None else str(cell) for cell in row) for row in rows) or "nothing"


def main(argv):
    args = parser().parse_args(argv)
    db = database.connect(args.db)
    try:
        print(run(db, args))
    except Refused as reason:
        print(f"Refused: {reason}", file=sys.stderr)
        return 1
    finally:
        db.close()
    return 0

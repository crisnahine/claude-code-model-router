"""What staff do from a shell: `python3 -m shop.admin --help`."""
import argparse
import datetime as dt
import sys

from shop import catalog, config, daily_report, db, ledger, money, stock
from shop.errors import ShopError
from shop.gateway import PaywickGateway
from shop.people import STAFF, Caller
from shop.refunds import service


def _item(text):
    line, _, units = text.partition(":")
    if not line.isdigit() or not units.isdigit():
        raise argparse.ArgumentTypeError(f"not LINE:UNITS: {text}")
    return int(line), int(units)


def _day(text):
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a day: {text}") from None


def _parser():
    parser = argparse.ArgumentParser(prog="python3 -m shop.admin", description="Larkmoor shop, from a shell.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="bring the database's schema up to date")

    product = commands.add_parser("add-product", help="put a product on sale")
    product.add_argument("sku")
    product.add_argument("title")
    product.add_argument("price", help="such as 12.50")
    product.add_argument("currency", choices=sorted(money.SYMBOLS))

    receive = commands.add_parser("receive", help="book a delivery into stock")
    receive.add_argument("sku")
    receive.add_argument("units", type=int)
    receive.add_argument("ref", help="the supplier's delivery note")

    refund = commands.add_parser("refund", help="ask for a refund")
    refund.add_argument("order", type=int)
    refund.add_argument("--item", type=_item, action="append", metavar="LINE:UNITS", help="all that is left if not given")
    refund.add_argument("--reason", default="")
    refund.add_argument("--as", dest="who", required=True, metavar="STAFF-ID")

    report = commands.add_parser("report", help="print a report")
    report.add_argument("name", choices=["daily", "stock", "ledger"])
    report.add_argument("day", type=_day, help="YYYY-MM-DD; the ledger takes its month")
    return parser


def run(conn, gateway, args):
    """Does what the arguments say and returns the text to print."""
    if args.command == "migrate":
        return "\n".join(db.migrate(conn)) or "nothing to do"
    if args.command == "add-product":
        catalog.add(conn, args.sku, args.title, money.parse_amount(args.price), args.currency)
        return f"{args.sku} is on sale"
    if args.command == "receive":
        stock.receive(conn, args.sku, args.units, args.ref)
        return f"{args.sku}: {stock.level(conn, args.sku)} in stock"
    if args.command == "refund":
        items = dict(args.item) if args.item else None
        if items is not None and len(items) != len(args.item):
            raise ShopError("a line is given twice")
        refund = service.refund_order(conn, gateway, args.order, Caller(args.who, STAFF), items, args.reason)
        return f"refund {refund.id}: {money.format_amount(refund.amount, refund.currency)}, {refund.status}"
    if args.name == "daily":
        return daily_report.report(conn, args.day)
    if args.name == "stock":
        return stock.listing(conn, args.day)
    return ledger.month_csv(conn, args.day.year, args.day.month)


def main(argv):
    args = _parser().parse_args(argv)
    conn = db.connect(config.DATABASE)
    try:
        print(run(conn, PaywickGateway(), args))
    except (ShopError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

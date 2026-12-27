"""What the archivists do from a shell."""
import argparse
import sys

from strongroom import config, db, deliver, ingest, items, report, withdraw
from strongroom.checks import repair, verify
from strongroom.errors import StoreError
from strongroom.jobs import runner


def _parser():
    parser = argparse.ArgumentParser(prog="strongroom.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    found = commands.add_parser("add-item", help="a new item")
    found.add_argument("reference")
    found.add_argument("title")
    found.add_argument("--closed-until", type=int, metavar="YEAR")
    found = commands.add_parser("add-scan", help="take in a scan of an item")
    found.add_argument("reference")
    found.add_argument("file")
    found = commands.add_parser("deliver", help="hand out the newest scan of an item")
    found.add_argument("reference")
    found.add_argument("folder")
    found.add_argument("--archivist", action="store_true", help="closed items too")
    found = commands.add_parser("withdraw", help="withdraw a scan")
    found.add_argument("reference")
    found.add_argument("number", type=int)
    found.add_argument("why")
    found = commands.add_parser("check", help="check all copies of an item's scans now")
    found.add_argument("reference")
    found = commands.add_parser("report", help="the numbers of a month")
    found.add_argument("month", help="such as 2026-11")
    commands.add_parser("night", help="the nightly jobs")
    return parser


def check_now(conn, reference):
    """One line for each copy of each scan of the item, with what was found and done."""
    out = []
    for scan in items.scans(conn, items.get(conn, reference)):
        places = conn.execute("SELECT place FROM copies WHERE scan_id = ? ORDER BY place DESC", (scan["id"],)).fetchall()
        for row in places:
            result = verify.check(conn, scan, row["place"])
            line = f"scan {scan['number']}, {row['place']}: {result}"
            if result != verify.GOOD:
                line += ", repaired" if repair.repair(conn, scan, row["place"]) else ", NOT repaired"
            out.append(line)
    return out


def run(conn, args):
    """The lines to print."""
    if args.command == "add-item":
        items.add(conn, args.reference, args.title, args.closed_until)
        return [f"{args.reference} added"]
    if args.command == "add-scan":
        return [f"scan {ingest.add_scan(conn, args.reference, args.file)} of {args.reference} added"]
    if args.command == "deliver":
        return [str(deliver.deliver(conn, args.reference, args.folder, args.archivist))]
    if args.command == "withdraw":
        withdraw.withdraw(conn, args.reference, args.number, args.why)
        return [f"scan {args.number} of {args.reference} withdrawn"]
    if args.command == "check":
        return check_now(conn, args.reference)
    if args.command == "report":
        return [f"{text}: {number}" for text, number in report.month(conn, args.month)]
    failed = runner.run(conn)
    return [f"failed: {', '.join(failed)}" if failed else "all jobs done"]


def main(argv=None):
    args = _parser().parse_args(argv)
    conn = db.connect(config.DATABASE)
    try:
        db.migrate(conn)
        lines = run(conn, args)
    except StoreError as error:
        print(f"strongroom: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

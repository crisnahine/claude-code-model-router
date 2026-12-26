"""Commands for whoever runs an installation: python3 -m stockroom.cli --help"""
import argparse
import dataclasses
import sys

from stockroom import app as application
from stockroom import catalogue
from stockroom.errors import StockError
from stockroom.jobs import nightly_count, reorder_report
from stockroom.models import CHANNELS, WEB
from stockroom.settings import from_environment


def _parser():
    parser = argparse.ArgumentParser(prog="stockroom")
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("load", help="fill a new database from a folder like data/")
    load.add_argument("folder")
    load.add_argument("database")
    level = commands.add_parser("level", help="show one level")
    level.add_argument("database")
    level.add_argument("warehouse")
    level.add_argument("sku")
    level.add_argument("--channel", choices=CHANNELS, default=WEB)
    count = commands.add_parser("count", help="write a count from the handhelds over the stock")
    count.add_argument("database")
    count.add_argument("file")
    report = commands.add_parser("reorder", help="list what is below its reorder point")
    report.add_argument("database")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    app = application.build(dataclasses.replace(from_environment(), database=args.database))
    try:
        if args.command == "load":
            catalogue.load_folder(args.folder, app.repository, app.service)
        elif args.command == "level":
            level = app.levels.get_level(args.sku, args.warehouse, args.channel)
            print(f"{level.sku} in {level.warehouse}: {level.on_hand} on hand, {level.reserved} reserved, "
                  f"{level.available} for {level.channel}")
        elif args.command == "count":
            result = nightly_count.run(args.file, app.repository, app.clock, app.settings.warehouses)
            print(f"{result.counted} counted, {result.changed} changed, {len(result.refused)} refused")
        elif args.command == "reorder":
            print(reorder_report.as_text(reorder_report.rows(app.repository, app.levels)), end="")
    except (StockError, catalogue.CatalogueError) as error:
        print(f"stockroom: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

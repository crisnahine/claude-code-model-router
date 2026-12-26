"""python3 -m causeway: routes, replay and report."""
import argparse
import json
import sys

from causeway import admin, clock, config
from causeway.errors import ConfigError
from causeway.gateway import Gateway
from causeway.replay import replay


def parser():
    top = argparse.ArgumentParser(prog="causeway", description="The API gateway of Tarnhollow Maps.")
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="list the routes")
    one = commands.add_parser("replay", help="put a file of requests through a gateway and count the answers")
    one.add_argument("file")
    one.add_argument("--report", metavar="CUSTOMER", help="then show this customer")
    one = commands.add_parser("report", help="show a customer as the config has it")
    one.add_argument("customer")
    one.add_argument("--at", default="2027-02-01T09:00:00.000Z", help="the time to show, as in the log")
    return top


def show(gateway, customer, now):
    if customer not in gateway.config.customers:
        print(f"causeway: there is no customer {customer!r}", file=sys.stderr)
        return 1
    print(json.dumps(admin.customer_report(gateway, customer, now), indent=2))
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        loaded = config.load()
    except ConfigError as error:
        print(f"causeway: {error}", file=sys.stderr)
        return 1
    if args.command == "routes":
        for route in loaded.routes:
            print(f"{route.method:<7}{route.path:<32}{route.group:<9}{route.service}")
        return 0
    if args.command == "report":
        return show(Gateway(loaded), args.customer, clock.parse(args.at))
    with open(args.file, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    gateway, statuses = replay(lines, loaded)
    for status, count in sorted(statuses.items()):
        print(f"{status}  {count}")
    if args.report:
        return show(gateway, args.report, clock.parse(gateway.log.lines[-1]["at"]))
    return 0

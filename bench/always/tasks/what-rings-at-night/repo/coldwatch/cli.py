"""The commands."""
import argparse
import sys

from coldwatch import rules


def main(argv):
    parser = argparse.ArgumentParser(prog="coldwatch")
    parser.add_argument("--file", default="alarms.ini")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="says whether the alarm file can be read")
    args = parser.parse_args(argv)
    try:
        found = rules.read(args.file)
    except (OSError, ValueError) as error:
        print(f"{args.file}: {error}", file=sys.stderr)
        return 1
    print(f"{len(found)} rules")
    return 0

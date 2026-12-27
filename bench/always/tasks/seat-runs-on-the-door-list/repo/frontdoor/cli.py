"""The command line: python3 -m frontdoor list|envelopes|scanners <export>."""
import argparse
import sys

from frontdoor import doorlist, envelopes, scanners
from frontdoor.export import ExportError, read_export

PRINTS = {"list": doorlist.render, "envelopes": envelopes.render, "scanners": scanners.render}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="frontdoor", description="Prints for the front of house.")
    parser.add_argument("what", choices=list(PRINTS))
    parser.add_argument("export", help="the export of the performance, a CSV file from the box office")
    args = parser.parse_args(argv)
    try:
        performance = read_export(args.export)
    except (OSError, ExportError) as error:
        print(f"frontdoor: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(PRINTS[args.what](performance))
    return 0

"""The commands. `python3 -m cairn --help` lists them."""
import argparse
import sys
from pathlib import Path

from cairn import build, check, load, pages
from cairn.measures import minutes
from cairn.shared.numbers import duration, kilometres, plural
from cairn.tags import tag_key

DATA = Path(__file__).resolve().parent.parent / "data"


def arguments():
    parser = argparse.ArgumentParser(prog="cairn", description="Builds the site of Fellmark Walks.")
    parser.add_argument("--data", default=str(DATA))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="write the site into a folder").add_argument("folder")
    walks = commands.add_parser("walks", help="list the walks")
    walks.add_argument("--tag", action="append", default=[], help="only walks with this tag. Can be given again")
    commands.add_parser("check", help="look for mistakes in the data")
    return parser


def main(argv=None):
    options = arguments().parse_args(argv)
    try:
        site = load.site(options.data)
        if options.command == "build":
            print(f"{plural(build.write(site, options.folder), 'file')} written")
        elif options.command == "check":
            found = check.problems(site)
            print("\n".join(found) or "All fine.")
            return 1 if found else 0
        else:
            wanted = {tag_key(tag) for tag in options.tag}
            for walk in site.walks:
                if wanted <= {tag_key(tag) for tag in walk.tags}:
                    print(f"{walk.number:>3}  {kilometres(walk.km):>8}  {duration(minutes(walk)):>10}  {pages.address(walk)}")
    except (OSError, ValueError) as error:
        print(f"cairn: {error}", file=sys.stderr)
        return 1
    return 0

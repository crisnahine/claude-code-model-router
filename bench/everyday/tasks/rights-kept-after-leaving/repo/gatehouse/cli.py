"""python3 -m gatehouse: asks and explains, from a snapshot of the directory. Nothing here changes the snapshot.

  role PERSON FOLDER      the person's role on a folder
  why PERSON FOLDER       every reason for that role, straight from the directory
  who FOLDER              everybody who may open a folder
  groups PERSON           the groups that a person counts in
  mails FOLDER...         the mails that new drawings in the folders would send
  replay LOG              plays a log of questions and changes, and prints every answer

  --data FOLDER           another snapshot than data/
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path
from typing import List

from gatehouse import digest, replay, review, snapshot
from gatehouse.errors import GatehouseError
from gatehouse.service import Gatehouse

DATA = Path(__file__).resolve().parent.parent / "data"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gatehouse", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, arguments in (("role", ("person", "folder")), ("why", ("person", "folder")), ("who", ("folder",)),
                            ("groups", ("person",))):
        command = commands.add_parser(name)
        for argument in arguments:
            command.add_argument(argument)
    commands.add_parser("mails").add_argument("folders", nargs="+")
    commands.add_parser("replay").add_argument("log", type=Path)
    return parser


def _moment(at: float) -> str:
    return dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _run(args: argparse.Namespace) -> str:
    directory = snapshot.load(args.data)
    if args.command == "replay":
        out = []
        for line, answer in replay.play(directory, replay.read(args.log)):
            asked = ", ".join(a if isinstance(a, str) else "..." if isinstance(a, dict) else str(a) for a in line["args"])
            result = "" if answer is None and line["do"] in replay.CHANGES else f" -> {json.dumps(answer)}"
            out.append(f"{_moment(line['at'])}  {line['do']}({asked}){result}\n")
        return "".join(out)
    if args.command == "why":
        return review.text(directory, args.person, args.folder, time.time())
    service = Gatehouse(directory)
    if args.command == "role":
        return f"{service.role(args.person, args.folder) or 'none'}\n"
    if args.command == "who":
        return "".join(f"{person} {role}\n" for person, role in service.who_may_open(args.folder).items())
    if args.command == "groups":
        return "".join(f"{group}\n" for group in service.groups_of(args.person))
    return "".join(json.dumps(mail) + "\n" for mail in digest.mails(service, args.folders))


def main(argv: List[str]) -> int:
    args = _parser().parse_args(argv)
    try:
        sys.stdout.write(_run(args))
    except (GatehouseError, OSError) as error:
        print(f"gatehouse: {error}", file=sys.stderr)
        return 1
    return 0

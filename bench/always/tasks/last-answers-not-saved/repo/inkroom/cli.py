"""python3 -m inkroom run PAPER CANDIDATES FOLDER, and python3 -m inkroom show FOLDER [CANDIDATE]"""
import argparse
import asyncio
import sys
from pathlib import Path

from . import paper, server
from .archive import FolderArchive
from .room import Room


def _run(args):
    names = [line.strip() for line in Path(args.candidates).read_text(encoding="utf-8").splitlines() if line.strip()]

    async def exam():
        room = Room(paper.load(args.paper), names, FolderArchive(args.folder), args.delay, args.slots)
        await server.serve(room, args.host, args.port)

    asyncio.run(exam())
    return 0


def _show(args):
    archive = FolderArchive(args.folder)
    if args.candidate is None:
        for candidate in archive.candidates():
            print(f"{candidate}  {len(archive.load(candidate))} answers")
        return 0
    answers = archive.load(args.candidate)
    if answers is None:
        print(f"inkroom: nothing from {args.candidate}", file=sys.stderr)
        return 1
    for item, text in sorted(answers.items()):
        print(f"[{item}] {text}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="inkroom")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="open a room")
    run.add_argument("paper")
    run.add_argument("candidates", help="a file with one candidate number on each line")
    run.add_argument("folder", help="the archive")
    run.add_argument("--host", default="0.0.0.0")
    run.add_argument("--port", type=int, default=7450)
    run.add_argument("--delay", type=float, default=3.0)
    run.add_argument("--slots", type=int, default=4)
    show = commands.add_parser("show", help="what the archive has")
    show.add_argument("folder")
    show.add_argument("candidate", nargs="?")
    args = parser.parse_args(argv)
    return {"run": _run, "show": _show}[args.command](args)

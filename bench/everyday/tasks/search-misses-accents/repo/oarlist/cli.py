"""The commands of `python3 -m oarlist` (docs/commands.md)."""
import argparse
import json
import sys
from pathlib import Path

from . import cards, dates, fees, importer, mailing, search, squads
from .errors import OarlistError
from .register import COLUMNS, Register
from .text import count, euros


def parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--data", type=Path, default=Path("data"), help="the data folder (default: data)")
    top = argparse.ArgumentParser(prog="oarlist", description="The register of the Merrow Water Rowing League.")
    commands = top.add_subparsers(dest="command", required=True)

    def add(name, about, run):
        one = commands.add_parser(name, help=about, parents=[shared])
        one.set_defaults(run=run)
        return one

    one = add("find", "find members by name or town", find)
    one.add_argument("words", nargs="+", metavar="WORD")
    one.add_argument("--former", action="store_true", help="members who have left too")
    one.add_argument("--json", action="store_true", help="print JSON")
    one = add("show", "all about a member", show)
    one.add_argument("number")
    one = add("list", "the members", list_members)
    one.add_argument("--club")
    one.add_argument("--former", action="store_true", help="members who have left too")
    one = add("card", "the card code of a member", card)
    one.add_argument("number")
    one = add("gate-list", "the codes that open the gates", gate_list)
    one.add_argument("--club")
    one = add("check-card", "whether a card opens the gates", check_card)
    one.add_argument("code")
    one = add("import", "take over a club's file", take_over)
    one.add_argument("file", type=Path)
    one.add_argument("--club", required=True)
    one.add_argument("--on", required=True, help="the day of the import")
    one = add("fees", "what the members pay for a year", list_fees)
    one.add_argument("year", type=int)
    one.add_argument("--club")
    one = add("squads", "the age groups of a year", list_squads)
    one.add_argument("year", type=int)
    one = add("mailing", "the addresses for the newsletter", list_addresses)
    one.add_argument("--club")
    return top


def line(member):
    left = f"  (left {member.left})" if member.left else ""
    return f"{member.number}  {member.name}  {member.club}  {member.town}{left}"


def find(register, args):
    found = search.find(register.members, " ".join(args.words), args.former)
    if args.json:
        return [json.dumps([search.shown(member) for member in found], ensure_ascii=False, indent=2)]
    return [line(member) for member in found] or ["Nobody found."]


def show(register, args):
    member = register.member(args.number)
    values = [(column.replace("_", " "), getattr(member, column)) for column in COLUMNS]
    return [f"{name + ':':<12}{'-' if value in (None, '') else value}" for name, value in values]


def list_members(register, args):
    return [line(member) for member in register.of_club(args.club, args.former)]


def card(register, args):
    member = register.member(args.number)
    if not cards.has_card(member):
        raise OarlistError(f"{member.number} is a friend of the club and has no card")
    return [cards.code(member)]


def gate_list(register, args):
    return [f"{number},{code}" for number, code in cards.gate_list(register.of_club(args.club))]


def check_card(register, args):
    member = cards.holder(register.members, args.code)
    return [f"opens: {line(member)}" if member else "doesn't open"]


def take_over(register, args):
    new = importer.take_over(register, args.file, args.club, dates.parse(args.on))
    return [line(member) for member in new] + [f"Took over {count(len(new), 'member')}."]


def list_fees(register, args):
    full = fees.for_year(fees.load(register.folder), args.year)
    lines = fees.report(register.of_club(args.club, former=True), args.year, full)
    return [f"{member.number}  {member.name}  {euros(cents)}" for member, cents in lines] + [
        f"{count(len(lines), 'member')}, {euros(sum(cents for _, cents in lines))} in all"]


def list_squads(register, args):
    return [squads.show(squads.report(register, args.year))]


def list_addresses(register, args):
    return mailing.addresses(register.of_club(args.club))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        for text in args.run(Register(args.data), args):
            print(text)
    except OarlistError as error:
        print(f"oarlist: {error}", file=sys.stderr)
        return 2
    return 0

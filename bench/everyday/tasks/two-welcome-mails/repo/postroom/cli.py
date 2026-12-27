"""The commands of `python3 -m postroom` (README.md, docs/runbook.md)."""
import argparse
import datetime
import json
import sys

from . import config, reports
from .app import Postroom
from .outside import HttpTransport, SystemClock
from .relay import Refused, TryLater

FOREVER = 100 * 365 * 86400


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="postroom", description="The mail of the Tansy & Rook plant shop.")
    commands = made.add_subparsers(dest="command", required=True)

    def add(name, about, *arguments):
        one = commands.add_parser(name, help=about)
        for argument in arguments:
            one.add_argument(argument)

    add("sign-up", "a new customer, with the welcome mail", "email", "name")
    add("close-account", "a customer leaves", "email")
    add("opt-out", "no more newsletters for this address", "email")
    add("shipped", "a parcel is on its way", "email", "order", "parcel")
    add("parcel-waiting", "a parcel waits at the pick-up point", "email", "order")
    add("password-link", "a link for a new password", "email", "link")
    add("work", "run the worker until it is stopped")
    add("history", "what the relay accepted for an address", "email")
    add("waiting", "mails that have not come to an end")
    add("buried", "mails that were given up")
    add("trace", "what the relay knows about a mail", "id")
    add("report", "numbers of the last 24 hours")
    add("tidy", "delete what ended more than 90 days ago")
    return made


def when(moment: float) -> str:
    return datetime.datetime.fromtimestamp(moment, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def run(args, post: Postroom) -> str:
    """Does what the command asks for and gives the text to print."""
    if args.command == "sign-up":
        post.sign_up(args.email, args.name)
    elif args.command == "close-account":
        post.close_account(args.email)
    elif args.command == "opt-out":
        post.opt_out(args.email)
    elif args.command == "shipped":
        post.order_shipped(args.email, args.order, args.parcel)
    elif args.command == "parcel-waiting":
        post.parcel_waiting(args.email, args.order)
    elif args.command == "password-link":
        post.password_link(args.email, args.link)
    elif args.command == "work":
        post.work(FOREVER)
    elif args.command == "history":
        return "\n".join(f"{when(m['sent_at'])}  {m['kind']:<16}{m['relay_id']}" for m in post.history(args.email)) or "nothing"
    elif args.command == "waiting":
        return "\n".join(f"{m['id']:>6}  {m['kind']:<16}{m['email']:<32}{m['state']:<6}{m['tries']} tries, due {when(m['due_at'])}"
                         for m in post.waiting()) or "nothing"
    elif args.command == "buried":
        return "\n".join(f"{m['id']:>6}  {m['kind']:<16}{m['email']:<32}{m['reason']}" for m in post.buried()) or "nothing"
    elif args.command == "trace":
        return json.dumps(post.trace(int(args.id)), indent=2)
    elif args.command == "report":
        return reports.as_text(post.report())
    elif args.command == "tidy":
        return f"{post.tidy()} deleted"
    return "done"


def main(argv=None, clock=None, transport=None, environ=None) -> int:
    args = parser().parse_args(argv)
    settings = config.from_environment(environ) if environ is not None else config.from_environment()
    post = Postroom(settings.database, clock or SystemClock(),
                    transport or HttpTransport(settings.relay_url, settings.relay_token), settings.worker)
    try:
        print(run(args, post))
    except (ValueError, Refused, TryLater) as error:
        print(f"postroom: {error}", file=sys.stderr)
        return 1
    return 0

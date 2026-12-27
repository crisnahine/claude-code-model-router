"""The commands of `python3 -m lanebook`."""
import argparse
import os
import signal
import sys
import time
from datetime import date

from lanebook import clock, probes, release, settings, timetable
from lanebook.app import App
from lanebook.http import server
from lanebook.store import Store


def tokens_of(config, environ):
    """Who a token belongs to, from the environment variables that the settings name."""
    missing = sorted(name for name in config.tokens.values() if not environ.get(name))
    if missing:
        raise SystemExit(f"set {', '.join(missing)} first")
    return {environ[name]: who for who, name in config.tokens.items()}


def init(args, config, out):
    store = Store(config.database)
    store.create()
    today = clock.local(clock.system_clock()).date()
    print(f"{timetable.fill(store, today, args.days)} slots until {timetable.last_day(store)}", file=out)


def serve(args, config, out):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    store = Store(config.database)
    app = App(config, store, clock.system_clock, probes.build(config, store, clock.system_clock), tokens_of(config, os.environ),
              log=lambda text: print(text, file=sys.stderr, flush=True))
    server.run(app, config.port)


def doctor(args, config, out, made=None):
    """Asks each dependency that is in use, and prints what it says. Returns 1 when one of them doesn't work."""
    made = made or probes.build(config, Store(config.database), clock.system_clock)
    failed = 0
    for dependency in config.dependencies:
        if not dependency.enabled:
            print(f"{dependency.name:<12}not in use", file=out)
            continue
        print(f"{dependency.name:<12}", end="", file=out, flush=True)
        try:
            print(made[dependency.name]() or "fine", file=out)
        except Exception as error:
            print(f"{type(error).__name__}: {error}", file=out)
            failed = 1
    return failed


def wait(args, config, out):
    try:
        tries = release.wait_until_ready(lambda: release.ask(args.base), time.sleep)
    except release.NotReady as error:
        print(error, file=sys.stderr)
        return 1
    print(f"ready after {tries} tries", file=out)


def show_day(args, config, out):
    for slot in timetable.day(Store(config.database), args.pool, args.day):
        lanes = "  ".join(f"{lane['lane']}: {lane.get('club') or lane['left']}" for lane in slot["lanes"])
        print(f"{clock.local(clock.from_stamp(slot['starts_at'])):%H:%M}  {slot['kind']:<20}{lanes}", file=out)


def main(argv=None, out=sys.stdout):
    top = argparse.ArgumentParser(prog="lanebook")
    top.add_argument("--config", help="another file than config/lanebook.json")
    commands = top.add_subparsers(dest="command", required=True)
    one = commands.add_parser("init")
    one.add_argument("--days", type=int, default=60)
    one.set_defaults(run=init)
    commands.add_parser("serve").set_defaults(run=serve)
    commands.add_parser("doctor").set_defaults(run=doctor)
    one = commands.add_parser("release")
    one.add_argument("base")
    one.set_defaults(run=wait)
    one = commands.add_parser("day")
    one.add_argument("pool")
    one.add_argument("day", type=date.fromisoformat)
    one.set_defaults(run=show_day)
    args = top.parse_args(argv)
    return args.run(args, settings.load(args.config) if args.config else settings.load(), out) or 0

"""The commands. docs/commands.md says what each one prints."""
import argparse
import sys
from pathlib import Path

from swellbook import bulletin, gaps, passes, tenths, times, trend
from swellbook.errors import SwellbookError
from swellbook.store import Store


def line(reading):
    return " ".join([times.show(reading.time), *map(tenths.show, (reading.wave, reading.gust, reading.pressure))])


def take(store, args):
    for path in args.files:
        yield f"{Path(path).name}: {store.take(passes.read(path))} readings"


def tidy(store, args):
    yield f"{store.tidy()} segments"


def show_bulletin(store, args):
    return bulletin.lines(store, times.day(args.day))


def readings(store, args):
    return map(line, store.between(args.buoy, times.parse(args.start), times.parse(args.end)))


def latest(store, args):
    for buoy in store.buoys():
        newest = store.newest(buoy)
        yield f"{buoy:<4} {line(newest)} {trend.show(trend.of(store, newest))}"


def show_gaps(store, args):
    return gaps.lines(store, args.buoy, times.day(args.day))


def parser():
    top = argparse.ArgumentParser(prog="swellbook")
    top.add_argument("--store", default="store")
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, run, *names, **more):
        one = commands.add_parser(name)
        one.set_defaults(run=run)
        for argument in names:
            one.add_argument(argument, **more)

    command("take", take, "files", nargs="+")
    command("tidy", tidy)
    command("bulletin", show_bulletin, "day")
    command("readings", readings, "buoy", "start", "end")
    command("latest", latest)
    command("gaps", show_gaps, "buoy", "day")
    return top


def main(argv, out=None):
    args = parser().parse_args(argv)
    out = out or sys.stdout
    try:
        for text in args.run(Store(args.store), args):
            print(text, file=out)
    except SwellbookError as error:
        print(f"swellbook: {error}", file=sys.stderr)
        return 1
    return 0

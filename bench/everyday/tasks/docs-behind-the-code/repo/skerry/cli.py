"""The `skerry` command."""
import argparse
import os
import signal
import sys

from skerry import __version__, access, config, upstreams

CONFIG = "/etc/skerry/skerry.ini"
UPSTREAMS = "/etc/skerry/upstreams"
PID = "/run/skerry/skerry.pid"


def parser():
    made = argparse.ArgumentParser(prog="skerry", description="A caching proxy for package indexes.")
    made.add_argument("--version", action="version", version=f"skerry {__version__}")
    commands = made.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="read a config file and say what is wrong with it")
    check.add_argument("--strict", action="store_true", help="fail on a warning too")
    check.add_argument("file", nargs="?", default=CONFIG, help="- reads standard input")
    run = commands.add_parser("run", help="start the proxy")
    run.add_argument("--config", default=CONFIG)
    run.add_argument("--upstreams", default=UPSTREAMS)
    reload = commands.add_parser("reload", help="have a running proxy read its config file again")
    reload.add_argument("--pid-file", default=PID)
    return made


def do_check(args, out):
    try:
        if args.file == "-":
            _, warnings = config.load(sys.stdin.read())
        else:
            _, warnings = config.load_file(args.file)
    except OSError as error:
        print(f"error: {error}", file=out)
        return 1
    except config.ConfigError as error:
        for fault in error.faults:
            print(f"error: {fault}", file=out)
        return 1
    for warning in warnings:
        print(f"warning: {warning}", file=out)
    if warnings and args.strict:
        return 1
    print("ok", file=out)
    return 0


def do_run(args, out):
    from skerry import server

    def read():
        settings, warnings = config.load_file(args.config)
        for warning in warnings:
            print(f"warning: {warning}", file=out)
        path = settings["access.token_file"]
        return settings, access.read_tokens(path) if path else None

    try:
        settings, tokens = read()
        with open(args.upstreams, encoding="utf-8") as file:
            routes = upstreams.parse(file.read())
    except (OSError, config.ConfigError, upstreams.UpstreamError) as error:
        print(f"error: {error}", file=out)
        return 1
    server.serve(settings, routes, tokens, read)
    return 0


def do_reload(args, out):
    with open(args.pid_file, encoding="utf-8") as file:
        os.kill(int(file.read()), signal.SIGHUP)
    print("asked the proxy to read its config file again", file=out)
    return 0


def main(argv, out=None):
    args = parser().parse_args(argv)
    return {"check": do_check, "run": do_run, "reload": do_reload}[args.command](args, out or sys.stdout)


def console():
    sys.exit(main(sys.argv[1:]))

"""`python3 -m meterhouse`: set a database up, import files that lie in a folder, serve, and print a statement."""
import argparse
import datetime
import json
import sys
from pathlib import Path
from wsgiref.simple_server import make_server

from meterhouse import __version__, billing
from meterhouse.app import App
from meterhouse.periods import Month
from meterhouse.store import Store
from meterhouse.web import Request, wsgi

TYPES = {".csv": "text/csv", ".txt": "text/plain", ".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}


def load(store, setup):
    """Put the sites, people and meters of a setup file into an empty database."""
    with store.transaction():
        for site in setup["sites"]:
            store.add_site(site["code"], site["name"], site["street"], site.get("closed_on"))
            for unit, numbers in site["units"].items():
                for number in numbers:
                    store.add_meter(number, site["code"], unit, {"P": "power", "H": "heat", "W": "water"}[number[0]])
        for person in setup["people"]:
            store.add_person(person["login"], person["name"], person["role"])
            if "token" in person:
                store.add_token(person["token"], person["login"], person["expires_on"])


def send(app, token, site, kind, path, trial):
    """Upload one file the way the portal does it, and return the answer."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": TYPES.get(path.suffix.lower(), "application/octet-stream"),
        "X-File-Name": path.name,
    }
    query = {"check": "1"} if trial else {}
    return app.handle(Request("POST", f"/sites/{site}/{kind}", query, headers, path.read_bytes()))


def parser():
    top = argparse.ArgumentParser(prog="meterhouse", description=__doc__)
    top.add_argument("--version", action="version", version=__version__)
    top.add_argument("--db", default="meterhouse.db", help="the database file (default: %(default)s)")
    commands = top.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("init", help="set up a new database")
    setup.add_argument("setup", type=Path, help="a JSON file with sites, people and meters, such as samples/setup.json")
    imported = commands.add_parser("import", help="import files")
    imported.add_argument("--token", required=True)
    imported.add_argument("--check", action="store_true", help="look at the files and keep nothing")
    imported.add_argument("site")
    imported.add_argument("kind", choices=["readings", "tenants", "tariffs", "documents"])
    imported.add_argument("files", nargs="+", type=Path)
    serve = commands.add_parser("serve", help="serve the portal's API on this machine")
    serve.add_argument("--port", type=int, default=8060)
    statement = commands.add_parser("statement", help="print the statement of a unit")
    statement.add_argument("site")
    statement.add_argument("unit")
    statement.add_argument("month", type=Month.parse)
    return top


def main(argv=None, clock=datetime.datetime.now, out=None):
    out = out or sys.stdout
    args = parser().parse_args(argv)
    store = Store(args.db)
    app = App(store, clock)
    try:
        if args.command == "init":
            load(store, json.loads(args.setup.read_text(encoding="utf-8")))
            print(f"{args.db} is ready.", file=out)
        elif args.command == "import":
            failed = 0
            for path in args.files:
                answer = send(app, args.token, args.site, args.kind, path, args.check)
                failed += answer.status != 200
                print(f"{path.name}: {json.dumps(answer.payload, ensure_ascii=False)}", file=out)
            return 1 if failed else 0
        elif args.command == "serve":
            with make_server("127.0.0.1", args.port, wsgi(app)) as server:
                print(f"http://127.0.0.1:{args.port}", file=out)
                server.serve_forever()
        elif args.command == "statement":
            made = billing.bill(store, args.site, args.unit, args.month)
            if made is None:
                print(f"Nobody had unit {args.unit} at the end of {args.month}.", file=out)
                return 1
            print(billing.statement(made, store.site(args.site)), end="", file=out)
    finally:
        store.close()
    return 0

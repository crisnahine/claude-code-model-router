"""Read lists page by page from the work's API, with changes between the pages, and report the pages. It knows no right answer.

stdin has {"yards": [{"tables", "walks": [{"list", "params", "sizes", "changes", "after"}]}], "scripts": tables}. A walk begins at the token
in `after` if there is one, asks for pages of the sizes in turn, and before page n + 1 it makes the changes under n. The database is a new one
for each walk that changes it. A yard with a "file" in place of "tables" has its database already."""
import datetime
import json
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from slipway import db as database  # noqa: E402
from slipway import ical, screen  # noqa: E402
from slipway.api import Api  # noqa: E402
from slipway.errors import ApiError  # noqa: E402
from slipway.walk import WalkError  # noqa: E402

NOW = datetime.datetime(2026, 11, 27, 4, 0)


def opened(tables=None, file=None):
    db = database.connect(file) if file else database.connect()
    if tables:
        database.load(db, tables)
    return db, Api(db, lambda: NOW)


def change(db, table, number, values):
    """values is None to delete a row, a list to add one, and a dict to set columns."""
    if values is None:
        db.execute(f"DELETE FROM {table} WHERE number = ?", (number,))
    elif isinstance(values, list):
        db.execute(f"INSERT INTO {table} VALUES ({', '.join('?' * len(values))})", values)
    else:
        for column, value in values.items():
            db.execute(f"UPDATE {table} SET {column} = ? WHERE number = ?", (value, number))


def walk(db, api, asked):
    pages, token = [], asked["after"]
    for n in range(asked["most"]):
        params = {**asked["params"], "size": asked["sizes"][n % len(asked["sizes"])]}
        if token is not None:
            params["after"] = token
        try:
            page = api.get(asked["list"], params)
        except ApiError as error:
            return pages + [[error.status, error.code]]
        except Exception as error:
            return pages + [[500, repr(error)[:200]]]
        token = page["next"]
        pages.append({"entries": page["entries"], "total": page["total"], "more": token is not None, "fields": sorted(page)})
        if token is None:
            break
        for each in asked["changes"].get(str(n + 1), []):
            change(db, *each)
    return pages


def main():
    given = json.load(sys.stdin)
    out = []
    for yard in given["yards"]:
        db, api = opened(yard.get("tables"), yard.get("file"))
        for asked in yard["walks"]:
            if asked["changes"]:
                own, its = opened(yard["tables"])
                out.append(walk(own, its, asked))
                own.close()
            else:
                out.append(walk(db, api, asked))
        db.close()
    db, api = opened(given["scripts"])
    scripts = []
    for script in (lambda: ical.calendar(api.get, NOW), lambda: screen.board(api.get)):
        try:
            scripts.append(script())
        except WalkError as error:
            scripts.append(f"WalkError: {error}")
    print("\n" + json.dumps({"walks": out, "scripts": scripts}))


main()

"""Send uploads to the work's application, each in a small world of its own, and report what came of them. It knows no right answer."""
import base64
import datetime
import json
import logging
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from meterhouse.app import App  # noqa: E402
from meterhouse.store import Store  # noqa: E402
from meterhouse.web import Request  # noqa: E402

TABLES = ("sites", "people", "tokens", "meters", "readings", "tenants", "tariffs", "documents")


def world():
    store = Store()
    store.add_site("wharf", "Wharf House", "1 Wharf Lane, Orrelby")
    store.add_site("mews", "Lantern Mews", "6 Lantern Mews, Pell", closed_on="2026-05-31")
    for unit in range(1, 5):
        store.add_meter(f"P-70{unit}", "wharf", str(unit), "power")
        store.add_meter(f"W-80{unit}", "wharf", str(unit), "water")
        store.save_reading(f"P-70{unit}", "2026-10-31", 1000000 * unit, 0)
        store.save_reading(f"W-80{unit}", "2026-10-31", 20000 * unit, 0)
        store.move_in("wharf", str(unit), ("Odile Farrant", "Bertil Kane", "Sanne Whitlock", "Ravi Holm")[unit - 1], "", f"202{unit}-04-01")
    for kind, price, fee in (("power", 2874, 490), ("water", 20640, 315)):
        store.save_tariff("wharf", kind, "2026-01-01", price, fee)
    for login, role in (("boss", "manager"), ("clerk", "clerk"), ("guest", "reader")):
        store.add_person(login, login, role)
        store.add_token(f"t-{login}", login, "2027-01-31")
    return store


def held(store):
    return {table: [list(map(repr, row)) for row in store.db.execute(f"SELECT * FROM {table} ORDER BY rowid")] for table in TABLES}


def play(case):
    store = world()
    app = App(store, lambda: datetime.datetime(2026, 12, 3, 5, 30))
    before = held(store)
    headers = {"Authorization": f"Bearer t-{case['who']}"} if case["who"] else {}
    if case["type"]:
        headers["Content-Type"] = case["type"]
    answer = app.handle(Request("POST", f"/sites/{case['site']}/{case['kind']}", case["query"], headers, base64.b64decode(case["body"])))
    after = held(store)
    log = [[repr(row[key]) for key in ("at", "site", "kind", "login", "outcome", "code", "line", "rows")]
           for row in store.db.execute("SELECT * FROM imports ORDER BY id")]
    store.close()
    return {"status": answer.status, "payload": answer.payload, "same": before == after, "held": after, "log": log}


logging.getLogger("meterhouse").addHandler(logging.NullHandler())
print("\n" + json.dumps([play(case) for case in json.load(sys.stdin)]))

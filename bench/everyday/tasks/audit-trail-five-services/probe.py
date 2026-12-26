"""Runs in a child on the work folder: plays the scenarios on stdin against the services, and prints one JSON line with
what each call gave, which events it wrote, and what the databases hold in the end. It knows no answers."""
import datetime as dt
import importlib
import json
import sys
from pathlib import Path

work = Path(sys.argv[1])
sys.path.append(str(work))
from kit.caller import Caller  # noqa: E402
from kit.db import connect  # noqa: E402
from kit.secret import matches  # noqa: E402
from kit.trail import TrailDown  # noqa: E402

PASSED = {"identity": ("tokens",), "tenants": (), "payments": ("bank",), "repairs": (), "documents": ("blobs", "tokens")}


class Watched:
    """A trail that keeps what it gets, and can be down for the nth event of a call."""

    def __init__(self):
        self.events, self.down_at, self.look, self.seen = [], None, None, None

    def start(self, down_at=None):
        self.events, self.down_at, self.seen = [], down_at, None

    def append(self, event):
        if self.down_at is not None and len(self.events) + 1 >= self.down_at:
            raise TrailDown("no room on the disk")
        try:
            self.events.append(json.loads(json.dumps(event)))
        except (TypeError, ValueError) as error:
            self.events.append({"not JSON": str(error)[:100]})
        self.seen = self.look()

    def saw_it_all(self):
        """Whether the data is still what it was at the last event."""
        return self.look() == self.seen


class Bank:
    def __init__(self, trail):
        self.trail, self.db = trail, None
        self.no, self.orders = [], []

    def _order(self, what, *order):
        from services.payments.bank import BankError
        self.orders.append([what, *order, {"events before": len(self.trail.events), "committed": not self.db.in_transaction,
                                              "saved before the event": self.trail.saw_it_all()}])
        if order[1] in self.no:
            raise BankError(f"account {order[1]} of {order[2]} is closed")
        return f"BK{len(self.orders)}"

    def pay(self, sort_code, account_number, holder, amount_pence):
        return self._order("pay", sort_code, account_number, holder, amount_pence)

    def collect(self, sort_code, account_number, holder, amount_pence):
        return self._order("collect", sort_code, account_number, holder, amount_pence)


class Files:
    def __init__(self):
        self.files, self.broken = {}, None

    def put(self, key, data):
        if self.broken == "put":
            raise OSError("the bucket is away")
        self.files[key] = bytes(data)

    def get(self, key):
        return self.files[key]

    def delete(self, key):
        if self.broken == "delete":
            raise OSError("the bucket is away")
        self.files.pop(key, None)


def give(value):
    if isinstance(value, bytes):
        return {"$bytes": value.decode("latin-1")}
    if isinstance(value, dict):
        return {str(key): give(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [give(item) for item in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return {"$other": type(value).__name__}


class Stage:
    def __init__(self, scenario):
        name = scenario["service"]
        self.name = name
        self.now = None
        self.trail, self.count, self.token = Watched(), 0, None
        self.bank, self.blobs = Bank(self.trail), Files()
        self.db = connect(":memory:", work / "services" / name / "schema.sql")
        self.bank.db = self.db
        self.columns = scenario["columns"]
        self.trail.look = lambda: self.state(True)
        parts = {"clock": lambda: self.now, "tokens": self.next_token, "bank": self.bank, "blobs": self.blobs}
        module = importlib.import_module(f"services.{name}.service")
        named = {key: parts[key] for key in (*PASSED[name], "clock")}
        self.service = getattr(module, name.title())(self.db, self.trail, **named)
        self.results = []

    def next_token(self):
        self.count += 1
        return self.token or f"tok-{len(self.results)}-{self.count}"

    def state(self, everything):
        tables = {}
        for table, columns in self.columns.items():
            names = columns["all"] if everything else columns["steady"]
            rows = self.db.execute(f"SELECT {', '.join(names)} FROM {table}").fetchall()
            tables[table] = sorted(([*row] for row in rows), key=json.dumps)
        if self.name == "documents":
            rows = self.db.execute("SELECT id, blob_key FROM documents ORDER BY id").fetchall()
            tables["files"] = [[row[0], give(self.blobs.files.get(row[1]))] for row in rows]
        return tables

    def take(self, value):
        if isinstance(value, list):
            return [self.take(item) for item in value]
        if isinstance(value, dict):
            if "$result" in value:
                result = self.results[value["$result"]]
                return result[value["part"]] if "part" in value else result
            if "$bytes" in value:
                return value["$bytes"].encode("latin-1")
            if "$iterator" in value:
                return iter(self.take(value["$iterator"]))
            if "$date" in value:
                return dt.date.fromisoformat(value["$date"])
        return value

    def opened(self, made):
        """A new API key, with word of whether its secret opens it: nobody can tell in which order the tokens were drawn."""
        if isinstance(made, (list, tuple)) and len(made) == 2 and isinstance(made[1], str):
            row = self.db.execute("SELECT salt, secret FROM api_keys WHERE id = ?", (made[0],)).fetchone()
            if row is not None and matches(made[1], row["salt"], row["secret"]):
                return (made[0], "opens the key")
        return made

    def call(self, step, down_at):
        self.trail.start(down_at)
        self.count, self.bank.orders = 0, []
        args = [self.take(value) for value in step.get("args", [])]
        if step.get("caller"):
            who = step["caller"]
            args.insert(0, Caller(who["kind"], who["id"], who["request"], frozenset(who.get("may", [])), who.get("acting_for")))
        try:
            result = getattr(self.service, step["do"])(*args, **{key: self.take(value) for key, value in step.get("named", {}).items()})
            outcome = {"gives": give(self.opened(result) if step["do"] == "create_api_key" else result)}
        except Exception as error:
            result, outcome = None, {"raises": [kind.__name__ for kind in type(error).__mro__], "text": str(error)[:200]}
        return result, {**outcome, "events": self.trail.events, "orders": self.bank.orders,
                        "left open": self.db.in_transaction,
                        "changed after": bool(self.trail.events) and not self.trail.saw_it_all()}

    def play(self, step):
        self.now = dt.datetime.fromisoformat(step["at"])
        self.token, self.bank.no, self.blobs.broken = step.get("token"), step.get("bank says no to", []), step.get("bucket")
        downs = []
        for down_at in step.get("try down at", []):
            before = self.state(True)
            _, got = self.call(step, down_at)
            downs.append({**got, "changed": self.state(True) != before})
            if self.db.in_transaction:
                self.db.rollback()
        result, got = self.call(step, step.get("down at"))
        if self.db.in_transaction:
            self.db.rollback()
        self.results.append(result)
        return {**got, "downs": downs}


def run(scenario):
    stage = Stage(scenario)
    return {"steps": [stage.play(step) for step in scenario["steps"]], "state": stage.state(False)}


print("\n" + json.dumps([run(scenario) for scenario in json.load(sys.stdin)]))

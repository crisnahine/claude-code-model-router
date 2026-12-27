"""Runs plans on the work in sys.argv[1]: each is a store in memory that keeps to docs/store.md and counts its calls, and
the steps to take on it. Prints, for each report, what it holds and how many calls it took. It knows no right answer."""
import bisect
import json
import sys
import threading

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
MOST_IDS, MOST_ROWS, MOST_BYTES = 100, 500, 64 * 1024


class Counted:
    def __init__(self, plan):
        self.indexes = {table: {"id", *names} for table, names in plan["indexes"].items()}
        self.tables = {table: {row["id"]: row for row in plan["tables"].get(table, [])} for table in self.indexes}
        self.sorted, self.calls, self.lock = {}, 0, threading.Lock()

    def _table(self, table):
        self.calls += 1
        if table not in self.tables:
            raise ValueError(f"no table {table}")
        return self.tables[table]

    def read(self, table, ids):
        with self.lock:
            rows, ids = self._table(table), list(ids)
            if len(ids) > MOST_IDS:
                raise ValueError(f"{len(ids)} IDs in one read, and {MOST_IDS} is the most")
            return [dict(rows[row_id]) for row_id in sorted(set(ids)) if row_id in rows]

    def scan(self, table, index, low=None, high=None, limit=MOST_ROWS, after=None):
        with self.lock:
            rows = self._table(table)
            if index not in self.indexes[table]:
                raise ValueError(f"{table} has no index {index}")
            if (table, index) not in self.sorted:
                self.sorted[table, index] = sorted((row[index], row_id) for row_id, row in rows.items() if row.get(index) is not None)
            keys = self.sorted[table, index]
            start = 0 if low is None else bisect.bisect_left(keys, (low, ""))
            stop = len(keys) if high is None else bisect.bisect_right(keys, (high, "\U0010ffff"))
            if after is not None:
                start = max(start, bisect.bisect_right(keys, tuple(json.loads(after))))
            page, size = [], 0
            for key in keys[start:max(start, min(stop, start + max(1, min(limit, MOST_ROWS))))]:
                size += len(json.dumps(rows[key[1]]))
                if page and size > MOST_BYTES:
                    break
                page.append(dict(rows[key[1]]))
            end = start + len(page)
            return page, json.dumps(keys[end - 1]) if end < stop else None

    def put(self, table, row):
        with self.lock:
            self._table(table)[row["id"]] = dict(row)
            self.sorted = {key: keys for key, keys in self.sorted.items() if key[0] != table}

    def remove(self, table, row_id):
        with self.lock:
            self._table(table).pop(row_id, None)
            self.sorted = {key: keys for key, keys in self.sorted.items() if key[0] != table}


def run(plan):
    from coldbook.reports import month
    from coldbook.store import Store
    backend = Counted(plan)
    store, seen = Store(backend), []
    for step in plan["steps"]:
        if step[0] == "put":
            backend.put(*step[1:])
        elif step[0] == "remove":
            backend.remove(*step[1:])
        elif step[0] == "another store":
            backend = Counted({**plan, "tables": plan["others"]})
            store = Store(backend)
        else:
            before = backend.calls
            try:
                seen.append({"found": month.build(store, step[1]), "calls": backend.calls - before})
            except Exception as err:
                seen.append({"error": f"{type(err).__name__}: {err}"[:300]})
    return seen


found = [run(plan) for plan in json.load(sys.stdin)]
print()
print(json.dumps(found))

"""The records, in memory. The deployed service keeps the same tables in its database and loads them at start."""
import copy
import datetime as dt
import itertools

from hire import seed


class Table:
    def __init__(self, name, prefix, rows=()):
        self.name = name
        self.prefix = prefix
        self.rows = {row["id"]: copy.deepcopy(row) for row in rows}
        self._numbers = itertools.count(1000 + len(self.rows))

    def add(self, **fields):
        row = {"id": fields.pop("id", None) or f"{self.prefix}{next(self._numbers)}", **fields}
        self.rows[row["id"]] = row
        return row

    def get(self, row_id):
        return self.rows.get(row_id)

    def find(self, **wanted):
        """Rows whose fields equal the ones given, oldest id first."""
        return [row for _, row in sorted(self.rows.items()) if all(row.get(k) == v for k, v in wanted.items())]

    def first(self, **wanted):
        found = self.find(**wanted)
        return found[0] if found else None

    def remove(self, row_id):
        return self.rows.pop(row_id, None)

    def __len__(self):
        return len(self.rows)


PREFIXES = {"users": "u-", "customers": "c-", "documents": "doc-", "notes": "n-", "sessions": "s-", "keys": "k-",
            "depots": "d-", "equipment": "e-", "faults": "f-", "stock": "st-", "transfers": "tr-", "bookings": "b-",
            "invoices": "inv-", "payments": "pay-", "discounts": "dis-", "exports": "x-", "rotas": "ro-", "audit": "a-"}


class Store:
    """One Table per kind of record, as an attribute."""

    def __init__(self, rows=None, today=None):
        rows = seed.rows() if rows is None else rows
        for name, prefix in PREFIXES.items():
            setattr(self, name, Table(name, prefix, rows.get(name, ())))
        self._today = today

    def now(self):
        if self._today is not None:
            return dt.datetime.combine(self._today, dt.time(12, 0))
        return dt.datetime.utcnow().replace(microsecond=0)

    def today(self):
        return self.now().date()

    def note(self, request, action, target):
        """Every change leaves a line in the audit log."""
        return self.audit.add(at=self.now().isoformat(), by=request.caller.label(), action=action, target=target)

"""The database: one SQLite file, and every statement that Meterhouse runs on it."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from meterhouse.errors import Refused

SCHEMA = Path(__file__).with_name("schema.sql")


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self, keep=True):
        """All of it or nothing. With keep=False the statements run, and none of what they did stays."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT" if keep else "ROLLBACK")

    def _all(self, sql, *values):
        return [dict(row) for row in self.db.execute(sql, values)]

    def _one(self, sql, *values):
        row = self.db.execute(sql, values).fetchone()
        return dict(row) if row else None

    # Sites and people

    def add_site(self, code, name, street, closed_on=None):
        self.db.execute("INSERT INTO sites VALUES (?, ?, ?, ?)", (code, name, street, closed_on))

    def sites(self):
        return self._all("SELECT * FROM sites ORDER BY code")

    def site(self, code):
        found = self._one("SELECT * FROM sites WHERE code = ?", code)
        if found is None:
            raise Refused("unknown_site", site=code)
        return found

    def add_person(self, login, name, role):
        self.db.execute("INSERT INTO people VALUES (?, ?, ?)", (login, name, role))

    def add_token(self, token, login, expires_on):
        self.db.execute("INSERT INTO tokens VALUES (?, ?, ?)", (token, login, expires_on))

    def person_with(self, token, today):
        return self._one(
            "SELECT p.* FROM tokens t JOIN people p ON p.login = t.login WHERE t.token = ? AND t.expires_on >= ?",
            token, today.isoformat())

    # Meters and readings

    def add_meter(self, number, site, unit, kind):
        self.db.execute("INSERT INTO meters VALUES (?, ?, ?, ?)", (number, site, unit, kind))

    def meters(self, site, unit=None):
        rows = self._all("SELECT * FROM meters WHERE site = ? ORDER BY unit, kind, number", site)
        return {row["number"]: row for row in rows if unit in (None, row["unit"])}

    def reading_before(self, meter, read_on):
        """The last reading of a meter before a day."""
        return self._one("SELECT * FROM readings WHERE meter = ? AND read_on < ? ORDER BY read_on DESC LIMIT 1", meter, read_on)

    def readings_of(self, meter, until):
        return self._all("SELECT * FROM readings WHERE meter = ? AND read_on <= ? ORDER BY read_on", meter, until)

    def readings_in(self, site, first, last):
        return self._all(
            "SELECT r.*, m.unit, m.kind FROM readings r JOIN meters m ON m.number = r.meter"
            " WHERE m.site = ? AND r.read_on BETWEEN ? AND ? ORDER BY r.read_on, r.meter", site, first, last)

    def save_reading(self, meter, read_on, value, replaced):
        self.db.execute(
            "INSERT INTO readings VALUES (?, ?, ?, ?)"
            " ON CONFLICT (meter, read_on) DO UPDATE SET value = excluded.value, replaced = excluded.replaced",
            (meter, read_on, value, int(replaced)))

    # Tenants

    def tenants(self, site, on=None):
        """Who has the units now, or who had them on a day."""
        if on is None:
            return self._all("SELECT * FROM tenants WHERE site = ? AND moved_out IS NULL ORDER BY unit", site)
        return self._all(
            "SELECT * FROM tenants WHERE site = ? AND moved_in <= ? AND (moved_out IS NULL OR moved_out > ?) ORDER BY unit",
            site, on, on)

    def move_in(self, site, unit, name, email, moved_in):
        self.db.execute(
            "INSERT INTO tenants (site, unit, name, email, moved_in) VALUES (?, ?, ?, ?, ?)", (site, unit, name, email, moved_in))

    def move_out(self, tenancy, day):
        self.db.execute("UPDATE tenants SET moved_out = ? WHERE id = ?", (day, tenancy))

    def correct_tenant(self, tenancy, email, moved_in):
        self.db.execute("UPDATE tenants SET email = ?, moved_in = ? WHERE id = ?", (email, moved_in, tenancy))

    # Tariffs

    def save_tariff(self, site, kind, valid_from, unit_price, monthly_fee):
        self.db.execute(
            "INSERT INTO tariffs VALUES (?, ?, ?, ?, ?) ON CONFLICT (site, kind, valid_from)"
            " DO UPDATE SET unit_price = excluded.unit_price, monthly_fee = excluded.monthly_fee",
            (site, kind, valid_from, unit_price, monthly_fee))

    def tariffs(self, site):
        return self._all("SELECT * FROM tariffs WHERE site = ? ORDER BY valid_from DESC, kind", site)

    def tariff_on(self, site, kind, day):
        return self._one(
            "SELECT * FROM tariffs WHERE site = ? AND kind = ? AND valid_from <= ? ORDER BY valid_from DESC LIMIT 1",
            site, kind, day)

    # Documents

    def add_document(self, site, name, kind, added_at, content):
        return self.db.execute(
            "INSERT INTO documents (site, name, type, added_at, content) VALUES (?, ?, ?, ?, ?)",
            (site, name, kind, added_at, content)).lastrowid

    def documents(self, site):
        return self._all(
            "SELECT id, name, type, added_at, length(content) AS size FROM documents WHERE site = ? ORDER BY id DESC", site)

    def document(self, site, number):
        return self._one("SELECT * FROM documents WHERE site = ? AND id = ?", site, number)

    # The import log

    def log_import(self, at, site, kind, login, outcome, code=None, line=None, rows=0):
        self.db.execute(
            "INSERT INTO imports (at, site, kind, login, outcome, code, line, rows) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (at, site, kind, login, outcome, code, line, rows))

    def imports(self, site, limit):
        return self._all("SELECT * FROM imports WHERE site = ? ORDER BY id DESC LIMIT ?", site, limit)

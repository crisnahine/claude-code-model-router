"""The people who rent from us."""
import csv
import io
import logging
import re
from pathlib import Path

from kit import clock as clocks
from kit.audit import Audit
from kit.db import connect, new_id
from kit.errors import Invalid, NotFound, Refused

log = logging.getLogger("tenants")

SCHEMA = Path(__file__).with_name("schema.sql")
STATUSES = ("applicant", "active", "leaving", "closed")
OPEN_FIELDS = ("id", "name", "email", "phone", "address", "status")
SENSITIVE_FIELDS = ("born", "support_needs")
CHANGEABLE = ("name", "email", "phone", "address", "born", "support_needs", "status")
OWN_CHANGES = {"email", "phone"}


def tidy(field, value):
    """A value as we keep it: the same phone number or address isn't kept in two spellings."""
    if value is None or not str(value).strip():
        return None
    value = " ".join(str(value).split())
    if field == "email":
        value = value.lower()
        if not re.fullmatch(r"[^@ ]+@[^@ ]+\.[^@ ]+", value):
            raise Invalid("That isn't an e-mail address.")
    if field == "phone":
        value = re.sub(r"[ ().-]", "", value)
        if not re.fullmatch(r"\+?[0-9]{6,15}", value):
            raise Invalid("That isn't a phone number.")
    if field == "born" and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise Invalid("A date of birth looks like 1984-05-31.")
    if field == "status" and value not in STATUSES:
        raise Invalid(f"A tenant is one of {', '.join(STATUSES)}.")
    return value


class Tenants:
    def __init__(self, db, trail, clock=clocks.now):
        self.db = db
        self.trail = trail
        self.audit = Audit("tenants", trail, clock)
        self.clock = clock

    def _refuse(self, caller, action, tenant_id, text, reason="no_permission"):
        self.audit.refused(caller, action, tenant_id and f"tenant:{tenant_id}", reason)
        raise Refused(text)

    def _row(self, tenant_id):
        row = self.db.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,)).fetchone()
        if row is None:
            raise NotFound("There is no such tenant.")
        return row

    def add(self, caller, name, **fields):
        """The id of a new tenant."""
        unknown = set(fields) - set(CHANGEABLE)
        if unknown or not name.strip():
            raise Invalid("A tenant needs a name, and only fields that we know.")
        values = {field: tidy(field, value) for field, value in {"name": name, **fields}.items()}
        if not caller.may("tenants.edit"):
            self._refuse(caller, "tenant.add", None, "You can't add tenants.")
        values.setdefault("status", "applicant")
        with self.db:
            tenant_id = new_id(self.db, "T")
            columns = ["id", "changed_at", *values]
            self.db.execute(f"INSERT INTO tenants ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                            [tenant_id, clocks.stamp(self.clock()), *values.values()])
            self.audit.done(caller, "tenant.add", f"tenant:{tenant_id}")
        return tenant_id

    # Looking

    def get(self, caller, tenant_id):
        """Name, contact and status. Birth and needs are in sensitive()."""
        row = self._row(tenant_id)
        if not caller.owns(tenant_id) and not caller.may("tenants.view"):
            self._refuse(caller, "tenant.view", tenant_id, "You can't see this tenant.")
        return {field: row[field] for field in OPEN_FIELDS}

    def sensitive(self, caller, tenant_id):
        """Date of birth and support needs."""
        row = self._row(tenant_id)
        if not caller.owns(tenant_id) and not caller.may("tenants.sensitive"):
            self._refuse(caller, "tenant.view_sensitive", tenant_id, f"You can't see this about {row['name']}.")
        if caller.acting_for is not None or not caller.owns(tenant_id):
            self.audit.done(caller, "tenant.view_sensitive", f"tenant:{tenant_id}")
        return {field: row[field] for field in SENSITIVE_FIELDS}

    def search(self, caller, text):
        """The ids and names of the tenants whose name, address, e-mail or phone has `text` in it."""
        if len(text.strip()) < 3:
            raise Invalid("Type at least three characters.")
        if not caller.may("tenants.view"):
            self._refuse(caller, "tenant.search", None, "You can't search the tenants.")
        like = f"%{text.strip()}%"
        rows = self.db.execute("SELECT id, name FROM tenants WHERE name LIKE ? OR address LIKE ? OR email LIKE ? "
                               "OR phone LIKE ? ORDER BY id LIMIT 50", (like,) * 4)
        return [dict(row) for row in rows]

    def export(self, caller, fields, status=None):
        """The tenants as CSV, for the yearly survey and the council."""
        fields = list(fields)
        if not fields or set(fields) - {*OPEN_FIELDS, *SENSITIVE_FIELDS}:
            raise Invalid("Name the fields that you want.")
        if not caller.may("tenants.export"):
            self._refuse(caller, "tenant.export", None, "You can't export tenants.")
        rows = self.db.execute("SELECT * FROM tenants WHERE ? IS NULL OR status = ? ORDER BY id",
                               (status, status)).fetchall()
        self.audit.done(caller, "tenant.export", None, count=len(rows), fields=sorted(fields))
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(fields)
        for row in rows:
            writer.writerow([row[field] for field in fields])
        return out.getvalue()

    # Changing

    def update(self, caller, tenant_id, **fields):
        """Changes the fields that are named. Tenants can change their own e-mail address and phone number."""
        row = self._row(tenant_id)
        if not fields or set(fields) - set(CHANGEABLE):
            raise Invalid("Name the fields that change.")
        values = {field: tidy(field, value) for field, value in fields.items()}
        if not caller.may("tenants.edit"):
            if not caller.owns(tenant_id):
                self._refuse(caller, "tenant.update", tenant_id, "You can't change this tenant.")
            if set(fields) - OWN_CHANGES:
                self._refuse(caller, "tenant.update", tenant_id, "Ask us to change this for you.", "field_not_allowed")
        changed = sorted(field for field, value in values.items() if value != row[field])
        if not changed:
            return
        details = {"fields": changed}
        if "status" in changed:
            details.update(status_from=row["status"], status_to=values["status"])
        with self.db:
            self._save(tenant_id, values)
            self.audit.done(caller, "tenant.update", f"tenant:{tenant_id}", **details)
        log.info("%s was updated", tenant_id)

    def _save(self, tenant_id, values):
        """Call it inside the transaction that it belongs to."""
        for field, value in values.items():
            self.db.execute(f"UPDATE tenants SET {field} = ?, changed_at = ? WHERE id = ?",
                            (value, clocks.stamp(self.clock()), tenant_id))

    def merge(self, caller, keep_id, drop_id):
        """Makes one tenant of two entries for the same person: what the first lacks comes from the second, and the
        second goes."""
        if keep_id == drop_id:
            raise Invalid("Name two entries.")
        keep, drop = self._row(keep_id), self._row(drop_id)
        if not caller.may("tenants.merge") or not caller.may("tenants.edit"):
            self._refuse(caller, "tenant.merge", keep_id, "You can't merge tenants.")
        gaps = {field: drop[field] for field in CHANGEABLE if keep[field] is None and drop[field] is not None}
        with self.db:
            self._save(keep_id, gaps)
            self.db.execute("DELETE FROM tenants WHERE id = ?", (drop_id,))
            self.audit.done(caller, "tenant.merge", f"tenant:{keep_id}", merged=f"tenant:{drop_id}")

    def close(self, caller, tenant_ids):
        """Closes the entries of several tenants, from any iterable of their ids. Those that are closed stay as they are.
        With an id that we don't know, none is closed."""
        if not caller.may("tenants.edit"):
            self._refuse(caller, "tenant.close", None, "You can't close tenants.")
        tenant_ids = list(tenant_ids)
        for tenant_id in tenant_ids:
            self._row(tenant_id)
        for tenant_id in tenant_ids:
            if self._row(tenant_id)["status"] == "closed":
                continue
            with self.db:
                self.db.execute("UPDATE tenants SET status = 'closed', changed_at = ? WHERE id = ?",
                                (clocks.stamp(self.clock()), tenant_id))
                self.audit.done(caller, "tenant.close", f"tenant:{tenant_id}")

    def erase(self, caller, tenant_id):
        """Removes everything that we hold here about a person, on their request."""
        row = self._row(tenant_id)
        if not caller.may("tenants.erase"):
            self._refuse(caller, "tenant.erase", tenant_id, "You can't erase tenants.")
        if row["status"] != "closed":
            self._refuse(caller, "tenant.erase", tenant_id, f"{row['name']} is still a tenant.", "still_open")
        with self.db:
            self.db.execute("DELETE FROM tenants WHERE id = ?", (tenant_id,))
            self.audit.done(caller, "tenant.erase", f"tenant:{tenant_id}")


def create(path, trail, **parts):
    return Tenants(connect(path, SCHEMA), trail, **parts)

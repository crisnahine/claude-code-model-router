"""Repairs: from the first call to the closed ticket."""
import datetime as dt
import logging
from pathlib import Path

from kit import clock as clocks
from kit.audit import Audit
from kit.db import connect, new_id
from kit.errors import Invalid, NotFound, Refused

log = logging.getLogger("repairs")

SCHEMA = Path(__file__).with_name("schema.sql")
PRIORITIES = ("low", "normal", "urgent")
NEXT = {
    "new": {"assigned", "closed"},
    "assigned": {"in_progress", "closed"},
    "in_progress": {"fixed", "assigned"},
    "fixed": {"closed", "in_progress"},
    "closed": set(),
}
CONTRACTOR_STEPS = {"in_progress", "fixed"}


class Repairs:
    def __init__(self, db, trail, clock=clocks.now):
        self.db = db
        self.trail = trail
        self.audit = Audit("repairs", trail, clock)
        self.clock = clock

    def _row(self, ticket_id):
        row = self.db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            raise NotFound("There is no such ticket.")
        return row

    def _is_theirs(self, caller, ticket):
        """Whether the caller is the contractor who has the ticket."""
        return caller.kind == "contractor" and ticket["contractor_id"] == caller.id

    def open(self, caller, tenant_id, description, priority="normal", access_code=None):
        """The id of a new ticket."""
        if not description.strip() or priority not in PRIORITIES:
            raise Invalid("Say what is broken, and how urgent it is.")
        if not caller.owns(tenant_id) and not caller.may("repairs.manage"):
            self.audit.refused(caller, "ticket.open", f"tenant:{tenant_id}")
            raise Refused("You can't open a ticket for this tenant.")
        now = clocks.stamp(self.clock())
        with self.db:
            ticket_id = new_id(self.db, "J")
            self.db.execute("INSERT INTO tickets (id, tenant_id, description, priority, status, access_code, opened_at, "
                            "changed_at) VALUES (?, ?, ?, ?, 'new', ?, ?, ?)",
                            (ticket_id, tenant_id, description.strip(), priority, access_code, now, now))
            self.audit.done(caller, "ticket.open", f"ticket:{ticket_id}", priority=priority)
        return ticket_id

    # Looking

    def ticket(self, caller, ticket_id):
        """A ticket with its notes. It says whether there is an access code, and not which."""
        row = self._row(ticket_id)
        if not (caller.owns(row["tenant_id"]) or self._is_theirs(caller, row) or caller.may("repairs.manage")):
            self.audit.refused(caller, "ticket.view", f"ticket:{ticket_id}")
            raise Refused("You can't see this ticket.")
        notes = self.db.execute("SELECT author, text, at FROM notes WHERE ticket_id = ? ORDER BY rowid", (ticket_id,))
        return {**{key: row[key] for key in row.keys() if key != "access_code"},
                "has_access_code": row["access_code"] is not None, "notes": [dict(note) for note in notes]}

    def access_code(self, caller, ticket_id):
        """The code of the key safe or the door."""
        row = self._row(ticket_id)
        if row["access_code"] is None:
            raise NotFound("This ticket has no access code.")
        if not caller.owns(row["tenant_id"]) and not caller.may("repairs.manage"):
            if caller.kind != "contractor":
                self.audit.refused(caller, "ticket.view_access_code", f"ticket:{ticket_id}")
                raise Refused("You can't see access codes.")
            if not self._is_theirs(caller, row):
                self.audit.refused(caller, "ticket.view_access_code", f"ticket:{ticket_id}", "not_assigned")
                raise Refused("This ticket isn't yours.")
        if caller.acting_for is not None or not caller.owns(row["tenant_id"]):
            self.audit.done(caller, "ticket.view_access_code", f"ticket:{ticket_id}")
        return row["access_code"]

    # Changing

    def assign(self, caller, ticket_id, contractor_id):
        """Gives a ticket to a contractor, or to another one."""
        row = self._row(ticket_id)
        if row["status"] in ("fixed", "closed"):
            raise Invalid("The work is done.")
        if not caller.may("repairs.manage"):
            self.audit.refused(caller, "ticket.assign", f"ticket:{ticket_id}")
            raise Refused("You can't assign tickets.")
        if row["contractor_id"] == contractor_id:
            return
        with self.db:
            status = "assigned" if row["status"] == "new" else row["status"]
            self.db.execute("UPDATE tickets SET contractor_id = ?, status = ?, changed_at = ? WHERE id = ?",
                            (contractor_id, status, clocks.stamp(self.clock()), ticket_id))
            before = None if row["contractor_id"] is None else f"contractor:{row['contractor_id']}"
            self.audit.done(caller, "ticket.assign", f"ticket:{ticket_id}",
                            **{"from": before, "to": None if contractor_id is None else f"contractor:{contractor_id}"})

    def set_status(self, caller, ticket_id, status):
        """Moves a ticket on. Contractors say when they start and when it is fixed, the office does the rest."""
        row = self._row(ticket_id)
        if status not in NEXT:
            raise Invalid(f"No status is called {status}.")
        if row["status"] == status:
            return
        if status not in NEXT[row["status"]]:
            raise Invalid(f"A ticket doesn't go from {row['status']} to {status}.")
        if not caller.may("repairs.manage"):
            if caller.kind != "contractor" or status not in CONTRACTOR_STEPS:
                self.audit.refused(caller, "ticket.status", f"ticket:{ticket_id}")
                raise Refused("The office does this.")
            if not self._is_theirs(caller, row):
                self.audit.refused(caller, "ticket.status", f"ticket:{ticket_id}", "not_assigned")
                raise Refused("This ticket isn't yours.")
        with self.db:
            self.db.execute("UPDATE tickets SET status = ?, changed_at = ? WHERE id = ?",
                            (status, clocks.stamp(self.clock()), ticket_id))
            if status == "closed":
                self.db.execute("UPDATE tickets SET access_code = NULL WHERE id = ?", (ticket_id,))
            self.audit.done(caller, "ticket.status", f"ticket:{ticket_id}", **{"from": row["status"], "to": status})

    def add_note(self, caller, ticket_id, text):
        row = self._row(ticket_id)
        if not text.strip():
            raise Invalid("The note is empty.")
        if not (caller.owns(row["tenant_id"]) or self._is_theirs(caller, row) or caller.may("repairs.manage")):
            self.audit.refused(caller, "ticket.note", f"ticket:{ticket_id}")
            raise Refused("You can't write on this ticket.")
        with self.db:
            self.db.execute("INSERT INTO notes (ticket_id, author, text, at) VALUES (?, ?, ?, ?)",
                            (ticket_id, f"{caller.kind}:{caller.id}", text.strip(), clocks.stamp(self.clock())))
            self.audit.done(caller, "ticket.note", f"ticket:{ticket_id}")

    def close_stale(self, caller, days=30):
        """Closes the tickets that have been fixed for so many days. Returns their ids. The nightly run calls it."""
        if not caller.may("repairs.manage"):
            self.audit.refused(caller, "ticket.status", None)
            raise Refused("You can't close tickets.")
        limit = self.clock() - dt.timedelta(days=days)
        rows = self.db.execute("SELECT id, changed_at FROM tickets WHERE status = 'fixed' ORDER BY id").fetchall()
        stale = [row["id"] for row in rows if clocks.read(row["changed_at"]) <= limit]
        for ticket_id in stale:
            self.set_status(caller, ticket_id, "closed")
        if stale:
            log.info("closed %d tickets", len(stale))
        return stale


def create(path, trail, **parts):
    return Repairs(connect(path, SCHEMA), trail, **parts)

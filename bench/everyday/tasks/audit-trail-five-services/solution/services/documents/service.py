"""Contracts, letters and proofs: files that belong to a tenant."""
import datetime as dt
import logging
from pathlib import Path

from kit import clock as clocks
from kit.audit import Audit
from kit.db import connect, new_id
from kit.errors import Invalid, NotFound, Refused
from kit.secret import new_token

log = logging.getLogger("documents")

SCHEMA = Path(__file__).with_name("schema.sql")
TYPES = ("pdf", "png", "jpg", "docx")
LONGEST_LINK = 30  # days


class Documents:
    def __init__(self, db, trail, blobs, clock=clocks.now, tokens=new_token):
        self.db = db
        self.trail = trail
        self.audit = Audit("documents", trail, clock)
        self.blobs = blobs
        self.clock = clock
        self.tokens = tokens

    def _row(self, document_id):
        row = self.db.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
        if row is None:
            raise NotFound("There is no such document.")
        return row

    def upload(self, caller, tenant_id, file_name, data):
        """The id of a new document."""
        kind = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
        if kind not in TYPES or not data:
            raise Invalid(f"We take files of these types: {', '.join(TYPES)}.")
        if not caller.owns(tenant_id) and not caller.may("documents.manage"):
            self.audit.refused(caller, "document.upload", f"tenant:{tenant_id}")
            raise Refused("You can't add documents for this tenant.")
        with self.db:
            document_id = new_id(self.db, "D")
            key = f"{tenant_id}/{document_id}/{file_name}"
            self.blobs.put(key, data)
            self.db.execute("INSERT INTO documents (id, tenant_id, file_name, type, bytes, blob_key, uploaded_at) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (document_id, tenant_id, file_name, kind, len(data), key, clocks.stamp(self.clock())))
            self.audit.done(caller, "document.upload", f"document:{document_id}", bytes=len(data), type=kind)
        return document_id

    # Looking

    def documents(self, caller, tenant_id):
        """A tenant's documents: a list of dicts."""
        if not caller.owns(tenant_id) and not caller.may("documents.manage"):
            self.audit.refused(caller, "document.list", f"tenant:{tenant_id}")
            raise Refused("You can't see the documents of this tenant.")
        rows = self.db.execute("SELECT id, file_name, type, bytes, on_hold, uploaded_at FROM documents "
                               "WHERE tenant_id = ? ORDER BY id", (tenant_id,))
        return [dict(row) for row in rows]

    def download(self, caller, document_id):
        """(file name, content)"""
        row = self._row(document_id)
        if not caller.owns(row["tenant_id"]) and not caller.may("documents.manage"):
            self.audit.refused(caller, "document.download", f"document:{document_id}")
            raise Refused(f"You can't open {row['file_name']}.")
        if caller.acting_for is not None or not caller.owns(row["tenant_id"]):
            self.audit.done(caller, "document.download", f"document:{document_id}")
        return row["file_name"], self.blobs.get(row["blob_key"])

    def share(self, caller, document_id, days=7):
        """The token of a link that opens the document without signing in. The gateway makes the address from it."""
        row = self._row(document_id)
        if not 1 <= days <= LONGEST_LINK:
            raise Invalid(f"A link works for 1 to {LONGEST_LINK} days.")
        if not caller.owns(row["tenant_id"]) and not caller.may("documents.manage"):
            self.audit.refused(caller, "document.share", f"document:{document_id}")
            raise Refused(f"You can't share {row['file_name']}.")
        token = self.tokens()
        with self.db:
            self.db.execute("INSERT INTO links (token, document_id, expires_at) VALUES (?, ?, ?)",
                            (token, document_id, clocks.stamp(self.clock() + dt.timedelta(days=days))))
            self.audit.done(caller, "document.share", f"document:{document_id}", days=days)
        return token

    def open_link(self, token, request_id):
        """(file name, content) for whoever has a link."""
        link = self.db.execute("SELECT * FROM links WHERE token = ?", (token,)).fetchone()
        if link is None:
            self.audit.write("document.open_link", "refused", None, request_id, reason="unknown_link")
            raise Refused("This link doesn't work.")
        target = f"document:{link['document_id']}"
        if self.clock() >= clocks.read(link["expires_at"]):
            self.audit.write("document.open_link", "refused", target, request_id, reason="link_expired")
            raise Refused("This link has run out. Ask for a new one.")
        row = self._row(link["document_id"])
        self.audit.write("document.open_link", "done", target, request_id)
        return row["file_name"], self.blobs.get(row["blob_key"])

    # Changing

    def hold(self, caller, document_id, on):
        """A document on hold can't be deleted."""
        row = self._row(document_id)
        if not caller.may("documents.manage"):
            self.audit.refused(caller, "document.hold", f"document:{document_id}")
            raise Refused("You can't put documents on hold.")
        if bool(row["on_hold"]) == bool(on):
            return
        with self.db:
            self.db.execute("UPDATE documents SET on_hold = ? WHERE id = ?", (int(bool(on)), document_id))
            self.audit.done(caller, "document.hold", f"document:{document_id}", on=bool(on))

    def delete(self, caller, document_id):
        row = self._row(document_id)
        if not caller.may("documents.manage"):
            self.audit.refused(caller, "document.delete", f"document:{document_id}")
            raise Refused("You can't delete documents.")
        if row["on_hold"]:
            self.audit.refused(caller, "document.delete", f"document:{document_id}", "on_hold")
            raise Refused(f"{row['file_name']} is on hold.")
        self._remove(caller, row)

    def _remove(self, caller, row):
        """The file goes last, since nothing brings it back."""
        with self.db:
            self.db.execute("DELETE FROM documents WHERE id = ?", (row["id"],))
            self.audit.done(caller, "document.delete", f"document:{row['id']}")
        self.blobs.delete(row["blob_key"])

    def purge(self, caller, days):
        """Deletes the documents that are older than so many days and not on hold. Returns how many. The nightly run
        calls it."""
        if not caller.may("documents.manage"):
            self.audit.refused(caller, "document.delete", None)
            raise Refused("You can't delete documents.")
        limit = self.clock() - dt.timedelta(days=days)
        rows = self.db.execute("SELECT * FROM documents WHERE on_hold = 0 ORDER BY id").fetchall()
        old = [row for row in rows if clocks.read(row["uploaded_at"]) < limit]
        for row in old:
            self._remove(caller, row)
        log.info("purged %d documents", len(old))
        return len(old)


def create(path, trail, blobs, **parts):
    return Documents(connect(path, SCHEMA), trail, blobs, **parts)

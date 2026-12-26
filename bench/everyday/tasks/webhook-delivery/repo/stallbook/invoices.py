"""Invoices: one per confirmed booking. Card payments are taken at the counter; this module keeps the books.

open -> paid -> refunded, open -> written_off, and paid -> kept when a booking is cancelled too late.
"""
from stallbook import money, pricing
from stallbook.errors import Conflict, NotFound
from stallbook.ids import next_id


class Invoices:
    def __init__(self, db, clock, events, markets, traders, notices):
        self.db = db
        self.clock = clock
        self.events = events
        self.markets = markets
        self.traders = traders
        self.notices = notices

    def issue(self, booking, actor):
        """The invoice of a booking that was just confirmed."""
        market = self.markets.get(booking["market_id"])
        trader = self.traders.get(booking["trader_id"])
        place = self.markets.pitch(booking["market_id"], booking["pitch"])
        lines = pricing.lines(place, market["weekday"], trader["trade"])
        difference = booking["price"] - pricing.total(lines)
        if difference:
            lines.append(("Price agreed when booked", difference, "4095"))
        with self.db.transaction():
            invoice_id = next_id(self.db, "IN-")
            self.db.execute(
                "INSERT INTO invoices (id, booking_id, status, total, issued_at) VALUES (?, ?, 'open', ?, ?)",
                (invoice_id, booking["id"], booking["price"], self.clock.now_text()))
            for position, (text, amount, ledger_code) in enumerate(lines, 1):
                self.db.execute(
                    "INSERT INTO invoice_lines (invoice_id, position, text, amount, ledger_code)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (invoice_id, position, text, amount, ledger_code))
            invoice = self.get(invoice_id)
            self._record("invoice.issued", invoice, actor)
        return invoice

    def pay(self, invoice_id, terminal_ref, actor):
        with self.db.transaction():
            self._check_open(invoice_id)
            self.db.execute("UPDATE invoices SET status = 'paid', paid_at = ? WHERE id = ?",
                            (self.clock.now_text(), invoice_id))
            invoice = self.get(invoice_id)
            self._record("invoice.paid", invoice, actor, payment={
                "method": "card", "amount": money.as_json(invoice["total"]), "_terminal_ref": terminal_ref})
        return invoice

    def payment_failed(self, invoice_id, code, text, terminal_ref, actor):
        """A card was refused. The invoice stays open, and the trader hears of it."""
        with self.db.transaction():
            self._check_open(invoice_id)
            invoice = self.get(invoice_id)
            self._record("invoice.payment.failed", invoice, actor,
                         failure={"code": code, "text": text, "_terminal_ref": terminal_ref})
            booking = self.db.one("SELECT * FROM bookings WHERE id = ?", (invoice["booking_id"],))
            self.notices.queue("payment_failed", self.traders.get(booking["trader_id"]),
                               {"invoice": invoice_id, "total": money.text(invoice["total"]), "why": text})
        return invoice

    def settle_cancelled(self, booking, in_time, actor):
        """What becomes of the invoice of a cancelled booking. A hold has none."""
        row = self.db.one("SELECT id, status FROM invoices WHERE booking_id = ?", (booking["id"],))
        if row is None:
            return None
        with self.db.transaction():
            if row["status"] == "open":
                self._set(row["id"], "written_off")
                self._record("invoice.written_off", self.get(row["id"]), actor)
            elif in_time:
                self._set(row["id"], "refunded")
                invoice = self.get(row["id"])
                self._record("invoice.refunded", invoice, actor, refund=money.as_json(invoice["total"]))
                self.notices.queue("refund", self.traders.get(booking["trader_id"]), {
                    "invoice": row["id"], "booking": booking["id"], "total": money.text(invoice["total"])})
            else:
                self._set(row["id"], "kept")
        return self.get(row["id"])

    def get(self, invoice_id):
        row = self.db.one("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
        if row is None:
            raise NotFound(f"no invoice {invoice_id}")
        invoice = dict(row)
        lines = self.db.all(
            "SELECT text, amount, ledger_code FROM invoice_lines WHERE invoice_id = ? ORDER BY position", (invoice_id,))
        invoice["lines"] = [dict(line) for line in lines]
        return invoice

    def of_booking(self, booking_id):
        row = self.db.one("SELECT id FROM invoices WHERE booking_id = ?", (booking_id,))
        return self.get(row["id"]) if row else None

    def _set(self, invoice_id, status):
        self.db.execute("UPDATE invoices SET status = ? WHERE id = ?", (status, invoice_id))

    def _check_open(self, invoice_id):
        status = self.get(invoice_id)["status"]
        if status != "open":
            raise Conflict(f"invoice {invoice_id} is {status}, not open", code="wrong_status")

    def _record(self, type, invoice, actor, **extra):
        data = {
            "invoice": {
                "id": invoice["id"],
                "booking_id": invoice["booking_id"],
                "status": invoice["status"],
                "total": money.as_json(invoice["total"]),
                "lines": [{"text": line["text"], "amount": money.as_json(line["amount"]),
                           "_ledger_code": line["ledger_code"]} for line in invoice["lines"]],
            },
            "_actor": actor,
        }
        data.update(extra)
        self.events.record(type, f"booking:{invoice['booking_id']}", data)

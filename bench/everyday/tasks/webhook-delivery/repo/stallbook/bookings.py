"""Bookings: a trader has a pitch for one day of a market.

held -> confirmed -> cancelled, or held -> cancelled, or held -> expired. Moving a booking keeps its status.
"""
from datetime import timedelta

from stallbook import money, pricing
from stallbook.clock import to_text
from stallbook.errors import BadRequest, Conflict, NotFound
from stallbook.ids import next_id
from stallbook.markets import parse_day

SOURCES = ("web", "phone", "counter")
LIVE = ("held", "confirmed")


class Bookings:
    def __init__(self, db, clock, events, markets, traders, invoices, notices, config):
        self.db = db
        self.clock = clock
        self.events = events
        self.markets = markets
        self.traders = traders
        self.invoices = invoices
        self.notices = notices
        self.config = config

    def hold(self, market_id, pitch, day, trader_id, source, actor):
        """Keep a pitch for a trader for hold_minutes, until somebody confirms."""
        if source not in SOURCES:
            raise BadRequest(f"source must be one of {', '.join(SOURCES)}")
        with self.db.transaction():
            trader = self.traders.get(trader_id)
            if trader["flagged"]:
                raise Conflict("this trader can't book at the moment", code="trader_flagged")
            self._check_future(day)
            market = self.markets.check_open(market_id, day)
            place = self.markets.pitch(market_id, pitch)
            self._check_free(market_id, pitch, day)
            price = pricing.total(pricing.lines(place, market["weekday"], trader["trade"]))
            booking_id = next_id(self.db, "BK-")
            now = self.clock.now()
            self.db.execute(
                "INSERT INTO bookings (id, market_id, pitch, day, trader_id, status, price, source, held_until,"
                " created_at) VALUES (?, ?, ?, ?, ?, 'held', ?, ?, ?, ?)",
                (booking_id, market_id, pitch, day, trader_id, price, source,
                 to_text(now + timedelta(minutes=self.config.hold_minutes)), to_text(now)))
            booking = self.get(booking_id)
            self._record("booking.held", booking, actor, held_until=booking["held_until"])
        return booking

    def confirm(self, booking_id, actor):
        """Turn a hold into a booking, with its invoice and the notice to the trader."""
        with self.db.transaction():
            booking = self.get(booking_id)
            if booking["status"] != "held":
                raise Conflict(f"booking {booking_id} is {booking['status']}, not held", code="wrong_status")
            self.db.execute("UPDATE bookings SET status = 'confirmed', held_until = NULL WHERE id = ?", (booking_id,))
            booking = self.get(booking_id)
            self._record("booking.confirmed", booking, actor)
            invoice = self.invoices.issue(booking, actor)
            self.notices.queue("booking_confirmed", self.traders.get(booking["trader_id"]), {
                "booking": booking_id, "market": self.markets.get(booking["market_id"])["name"],
                "pitch": booking["pitch"], "day": booking["day"], "total": money.text(invoice["total"])})
        return booking

    def move(self, booking_id, pitch, day, actor):
        """Give a booking another pitch or another day in the same market. The price stays what was agreed."""
        with self.db.transaction():
            booking = self.get(booking_id)
            if booking["status"] not in LIVE:
                raise Conflict(f"booking {booking_id} is {booking['status']}", code="wrong_status")
            pitch = pitch or booking["pitch"]
            day = day or booking["day"]
            if (pitch, day) == (booking["pitch"], booking["day"]):
                raise BadRequest("the booking is there already")
            self._check_future(day)
            self.markets.check_open(booking["market_id"], day)
            self.markets.pitch(booking["market_id"], pitch)
            self._check_free(booking["market_id"], pitch, day)
            self.db.execute("UPDATE bookings SET pitch = ?, day = ? WHERE id = ?", (pitch, day, booking_id))
            before = {"pitch": booking["pitch"], "day": booking["day"]}
            booking = self.get(booking_id)
            self._record("booking.moved", booking, actor, **{"from": before})
        return booking

    def cancel(self, booking_id, reason, actor, note=""):
        """Give a pitch back. The invoice, if there is one, is refunded or written off (docs/pricing.md)."""
        with self.db.transaction():
            booking = self.get(booking_id)
            if booking["status"] not in LIVE:
                raise Conflict(f"booking {booking_id} is {booking['status']}", code="wrong_status")
            self.db.execute("UPDATE bookings SET status = 'cancelled', held_until = NULL WHERE id = ?", (booking_id,))
            booking = self.get(booking_id)
            self._record("booking.cancelled", booking, actor, reason=reason, _staff_note=note)
            days_left = (parse_day(booking["day"]) - self.clock.now().date()).days
            self.invoices.settle_cancelled(booking, days_left >= self.config.refund_days, actor)
        return booking

    def expire_holds(self):
        """Let go of every hold whose time is up. App.tick calls this."""
        now = self.clock.now_text()
        rows = self.db.all("SELECT id FROM bookings WHERE status = 'held' AND held_until <= ? ORDER BY id", (now,))
        for row in rows:
            with self.db.transaction():
                self.db.execute("UPDATE bookings SET status = 'expired', held_until = NULL WHERE id = ?", (row["id"],))
                self._record("booking.expired", self.get(row["id"]), "system")
        return len(rows)

    def get(self, booking_id):
        row = self.db.one("SELECT * FROM bookings WHERE id = ?", (booking_id,))
        if row is None:
            raise NotFound(f"no booking {booking_id}")
        return dict(row)

    def find(self, market_id=None, day=None, trader_id=None, status=None):
        clauses, values = [], []
        for column, value in (("market_id", market_id), ("day", day), ("trader_id", trader_id), ("status", status)):
            if value is not None:
                clauses.append(f"{column} = ?")
                values.append(value)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        return [dict(row) for row in self.db.all(f"SELECT * FROM bookings{where} ORDER BY id", values)]

    def _check_future(self, day):
        if parse_day(day) < self.clock.now().date():
            raise BadRequest("day is in the past")

    def _check_free(self, market_id, pitch, day):
        taken = self.db.one(
            "SELECT id FROM bookings WHERE market_id = ? AND day = ? AND pitch = ? AND status IN ('held', 'confirmed')",
            (market_id, day, pitch))
        if taken:
            raise Conflict(f"pitch {pitch} is taken on {day}", code="pitch_taken")

    def _record(self, type, booking, actor, **extra):
        data = {
            "booking": {
                "id": booking["id"],
                "market_id": booking["market_id"],
                "pitch": booking["pitch"],
                "day": booking["day"],
                "status": booking["status"],
                "price": money.as_json(booking["price"]),
                "_source": booking["source"],
            },
            "trader": self.traders.in_event(self.traders.get(booking["trader_id"])),
            "_actor": actor,
        }
        data.update(extra)
        self.events.record(type, f"booking:{booking['id']}", data)

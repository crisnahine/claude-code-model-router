"""Markets, their pitches and the days on which they are closed."""
from datetime import date

from stallbook.errors import BadRequest, Conflict, NotFound
from stallbook.ids import next_id


def parse_day(text, name="day"):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise BadRequest(f"{name} must be a date like 2026-03-07") from None


class Markets:
    def __init__(self, db, clock, events):
        self.db = db
        self.clock = clock
        self.events = events

    def create(self, name, town, weekday, opens, closes, pitches):
        if weekday not in range(7):
            raise BadRequest("weekday must be 0 (Monday) to 6 (Sunday)")
        if not pitches:
            raise BadRequest("a market needs at least one pitch")
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM markets WHERE name = ?", (name,)):
                raise Conflict(f"there is a market called {name!r} already", code="market_exists")
            market_id = next_id(self.db, "MK-")
            self.db.execute("INSERT INTO markets (id, name, town, weekday, opens, closes) VALUES (?, ?, ?, ?, ?, ?)",
                            (market_id, name, town, weekday, opens, closes))
            for pitch in pitches:
                self.db.execute(
                    "INSERT INTO pitches (market_id, code, metres, power, corner) VALUES (?, ?, ?, ?, ?)",
                    (market_id, pitch["code"], pitch["metres"], int(pitch.get("power", False)),
                     int(pitch.get("corner", False))))
        return self.get(market_id)

    def get(self, market_id):
        row = self.db.one("SELECT * FROM markets WHERE id = ?", (market_id,))
        if row is None:
            raise NotFound(f"no market {market_id}")
        return dict(row)

    def all(self):
        return [dict(row) for row in self.db.all("SELECT * FROM markets ORDER BY id")]

    def pitches(self, market_id):
        rows = self.db.all("SELECT code, metres, power, corner FROM pitches WHERE market_id = ? ORDER BY code",
                           (market_id,))
        return [dict(row) for row in rows]

    def pitch(self, market_id, code):
        for pitch in self.pitches(market_id):
            if pitch["code"] == code:
                return pitch
        raise NotFound(f"market {market_id} has no pitch {code}")

    def check_open(self, market_id, day):
        """The market, if it trades on this day. Raises Conflict when it doesn't."""
        market = self.get(market_id)
        if parse_day(day).weekday() != market["weekday"]:
            raise Conflict(f"{market['name']} doesn't trade on {day}", code="market_closed")
        shut = self.db.one("SELECT reason FROM market_closures WHERE market_id = ? AND day = ?", (market_id, day))
        if shut:
            raise Conflict(f"{market['name']} is closed on {day}: {shut['reason']}", code="market_closed")
        return market

    def close_day(self, market_id, day, reason, actor):
        """Close a market for one day. The bookings of that day stay as they are: the office moves or cancels them."""
        market = self.check_open(market_id, day)
        with self.db.transaction():
            self.db.execute("INSERT INTO market_closures (market_id, day, reason) VALUES (?, ?, ?)",
                            (market_id, day, reason))
            count = self.db.one(
                "SELECT COUNT(*) AS n FROM bookings"
                " WHERE market_id = ? AND day = ? AND status IN ('held', 'confirmed')",
                (market_id, day))["n"]
            self.events.record("market.closed", f"market:{market_id}", {
                "market": {"id": market_id, "name": market["name"], "town": market["town"]},
                "day": day,
                "reason": reason,
                "bookings": count,
                "_actor": actor,
            })

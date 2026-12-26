"""Traders: who can book, and what we think of them."""
import re

from stallbook.errors import BadRequest, Conflict, NotFound
from stallbook.ids import next_id

TRADES = ("food", "produce", "crafts", "clothing", "antiques", "plants", "services")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FLAG_AT = 60


class Traders:
    def __init__(self, db, clock, events):
        self.db = db
        self.clock = clock
        self.events = events

    def register(self, name, trade, email, actor):
        name = " ".join(str(name or "").split())
        if not name:
            raise BadRequest("name must not be empty")
        if trade not in TRADES:
            raise BadRequest(f"trade must be one of {', '.join(TRADES)}")
        if not isinstance(email, str) or not EMAIL.match(email):
            raise BadRequest("email must be an address")
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM traders WHERE email = ?", (email.lower(),)):
                raise Conflict("a trader with this address exists already", code="trader_exists")
            trader_id = next_id(self.db, "TR-")
            self.db.execute("INSERT INTO traders (id, name, trade, email, registered_at) VALUES (?, ?, ?, ?, ?)",
                            (trader_id, name, trade, email.lower(), self.clock.now_text()))
            trader = self.get(trader_id)
            self.events.record("trader.registered", f"trader:{trader_id}",
                               {"trader": self.in_event(trader), "_actor": actor})
        return trader

    def get(self, trader_id):
        row = self.db.one("SELECT * FROM traders WHERE id = ?", (trader_id,))
        if row is None:
            raise NotFound(f"no trader {trader_id}")
        return dict(row)

    def all(self):
        return [dict(row) for row in self.db.all("SELECT * FROM traders ORDER BY id")]

    def set_risk(self, trader_id, score, actor):
        """The office's own judgement, 0 to 100. From 60 up the trader is flagged and can't hold a pitch any more."""
        if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= 100:
            raise BadRequest("risk score must be a whole number from 0 to 100")
        with self.db.transaction():
            before = self.get(trader_id)
            flagged = int(score >= FLAG_AT)
            self.db.execute("UPDATE traders SET risk_score = ?, flagged = ? WHERE id = ?", (score, flagged, trader_id))
            trader = self.get(trader_id)
            if flagged and not before["flagged"]:
                self.events.record("trader.flagged", f"trader:{trader_id}",
                                   {"trader": self.in_event(trader), "score": score, "_actor": actor})
        return trader

    @staticmethod
    def in_event(trader):
        return {"id": trader["id"], "name": trader["name"], "trade": trader["trade"],
                "_risk_score": trader["risk_score"]}

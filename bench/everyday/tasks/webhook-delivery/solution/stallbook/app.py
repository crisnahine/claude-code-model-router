"""Puts the service together. docs/architecture.md has the picture."""
from stallbook import maintenance
from stallbook.audit import AuditLog
from stallbook.bookings import Bookings
from stallbook.clock import SystemClock
from stallbook.db import Database
from stallbook.events import EventLog
from stallbook.http.router import build_router
from stallbook.invoices import Invoices
from stallbook.markets import Markets
from stallbook.net import HttpTransport
from stallbook.notices import Notices
from stallbook.traders import Traders
from stallbook.webhooks.deliveries import Deliveries
from stallbook.webhooks.endpoints import EndpointRegister
from stallbook.webhooks.sender import Webhooks


class App:
    """One service on one database. A test gives it a clock and a transport of its own."""

    def __init__(self, config, clock=None, transport=None):
        self.config = config
        self.clock = clock or SystemClock()
        self.transport = transport or HttpTransport()
        self.db = Database(config.database)
        self.events = EventLog(self.db, self.clock)
        self.markets = Markets(self.db, self.clock, self.events)
        self.traders = Traders(self.db, self.clock, self.events)
        self.notices = Notices(self.db, self.clock, self.transport, config)
        self.invoices = Invoices(self.db, self.clock, self.events, self.markets, self.traders, self.notices)
        self.bookings = Bookings(self.db, self.clock, self.events, self.markets, self.traders, self.invoices,
                                 self.notices, config)
        self.audit = AuditLog(self.db, self.events)
        self.endpoints = EndpointRegister(self.db, self.clock)
        self.deliveries = Deliveries(self.db, self.clock, self.events, self.endpoints)
        self.webhooks = Webhooks(self.deliveries, self.endpoints, self.clock, self.transport, config)
        self.router = build_router(self)

    def handle(self, request):
        """Answer one request of the HTTP API."""
        return self.router.handle(request)

    def tick(self):
        """The background jobs. The server calls this every few seconds."""
        self.bookings.expire_holds()
        self.audit.catch_up()
        self.notices.flush()
        self.webhooks.run()

    def nightly(self):
        """The clean-up, once a night."""
        return maintenance.run(self)

    def close(self):
        self.db.close()

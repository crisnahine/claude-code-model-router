"""What the tests of the services share."""
import datetime as dt

from kit.caller import Caller
from kit.trail import MemoryTrail
from services.identity.service import ROLES

START = dt.datetime(2026, 11, 2, 9, 30, tzinfo=dt.timezone(dt.timedelta(hours=1)))


class Clock:
    """A clock that stands still until a test moves it."""

    def __init__(self, moment=START):
        self.moment = moment

    def __call__(self):
        return self.moment

    def move(self, **span):
        self.moment += dt.timedelta(**span)


def staff(role, user_id="S-104", acting_for=None):
    return Caller("staff", user_id, "req-1", frozenset(ROLES[role]), acting_for)


def tenant(tenant_id):
    return Caller("tenant", tenant_id, "req-2")


def contractor(contractor_id):
    return Caller("contractor", contractor_id, "req-3")


def service(*permissions, name="nightly"):
    return Caller("service", name, "req-4", frozenset(permissions))


def trail():
    return MemoryTrail()

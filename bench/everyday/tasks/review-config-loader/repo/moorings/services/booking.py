"""Holds on seats and vehicle space, from the first click until the money is there."""
import datetime
import itertools
import threading
from dataclasses import dataclass
from typing import Optional


class Full(Exception):
    """The sailing has no room for this party."""


class Closed(Exception):
    """Too close to departure for a booking."""


@dataclass(frozen=True)
class Party:
    passengers: int
    vehicle_metres: float = 0.0


@dataclass
class Hold:
    number: int
    sailing: str
    party: Party
    until: datetime.datetime
    paid: bool = False


@dataclass(frozen=True)
class Sailing:
    code: str
    departs: datetime.datetime
    seats: int
    lane_metres: float


class HoldBook:
    """The holds of one process. Paid ones never run out."""

    def __init__(self, config, now):
        self._config = config
        self._now = now
        self._lock = threading.Lock()
        self._numbers = itertools.count(1)
        self._holds = {}

    def hold(self, sailing, party):
        now = self._now()
        limit = self._config.get_int("booking.max_passengers")
        group_size = self._config.get_int("booking.group_size")
        if party.passengers > limit and party.passengers < group_size:
            raise ValueError(f"{party.passengers} passengers are too many for one booking and too few for a group")
        if now >= sailing.departs - self._seconds("booking.close_before"):
            raise Closed(sailing.code)
        length = "booking.hold_group" if party.passengers >= group_size else "booking.hold"
        with self._lock:
            self._drop_old(now)
            seats, metres = self._taken(sailing.code)
            if seats + party.passengers > sailing.seats or metres + party.vehicle_metres > sailing.lane_metres:
                raise Full(sailing.code)
            until = min(now + self._seconds(length), sailing.departs)
            hold = Hold(next(self._numbers), sailing.code, party, until)
            self._holds[hold.number] = hold
        return hold

    def pay(self, number) -> Optional[Hold]:
        """The hold, now paid, or None when it ran out before."""
        with self._lock:
            self._drop_old(self._now())
            hold = self._holds.get(number)
            if hold:
                hold.paid = True
            return hold

    def free(self, sailing):
        with self._lock:
            self._drop_old(self._now())
            seats, metres = self._taken(sailing.code)
        return sailing.seats - seats, round(sailing.lane_metres - metres, 2)

    def _taken(self, code):
        parties = [hold.party for hold in self._holds.values() if hold.sailing == code]
        return sum(party.passengers for party in parties), sum(party.vehicle_metres for party in parties)

    def _drop_old(self, now):
        for number in [number for number, hold in self._holds.items() if not hold.paid and hold.until <= now]:
            del self._holds[number]

    def _seconds(self, name):
        return datetime.timedelta(seconds=self._config.get_duration(name))

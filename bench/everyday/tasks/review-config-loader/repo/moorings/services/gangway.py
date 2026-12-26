"""Boarding: when the gates open, and which vehicle stands in which lane."""
import datetime
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Vehicle:
    plate: str
    kind: str  # one of the words in gangway.deck.order
    length: float
    is_tall: bool = False


@dataclass
class Lane:
    number: int
    length: float
    gap: float
    vehicles: List[Vehicle] = field(default_factory=list)

    @property
    def used(self):
        return sum(vehicle.length + self.gap for vehicle in self.vehicles)

    def takes(self, vehicle):
        return self.used + vehicle.length <= self.length


@dataclass
class LoadingPlan:
    lanes: List[Lane]
    left_behind: List[Vehicle]

    def as_text(self):
        out = []
        for lane in self.lanes:
            plates = " ".join(vehicle.plate for vehicle in lane.vehicles) or "-"
            out.append(f"Lane {lane.number}: {lane.used:5.1f} m  {plates}")
        if self.left_behind:
            out.append("No room: " + " ".join(vehicle.plate for vehicle in self.left_behind))
        return "\n".join(out)


def gates(departs, config):
    """(when the gates open, when they close)"""
    return tuple(departs - datetime.timedelta(seconds=config.get_duration(f"gangway.{name}"))
                 for name in ("gates_open", "gates_close"))


def plan(vehicles, config):
    """Fills the lanes in the order of the configuration, the long vehicles of a kind first. Tall ones go to the lanes
    under the high part of the deck, and low ones go there only when all others are full."""
    order = config.get_list("gangway.deck.order")
    unknown = {vehicle.kind for vehicle in vehicles} - set(order)
    if unknown:
        raise ValueError(f"no place in the order for {', '.join(sorted(unknown))}")
    tall = {int(number) for number in config.get_list("gangway.deck.tall_lanes")}
    length = float(config.get_decimal("gangway.deck.lane_length"))
    gap = float(config.get_decimal("gangway.deck.gap"))
    lanes = [Lane(number, length, gap) for number in range(1, config.get_int("gangway.deck.lanes") + 1)]
    left_behind = []
    for vehicle in sorted(vehicles, key=lambda v: (not v.is_tall, order.index(v.kind), -v.length, v.plate)):
        fitting = [lane for lane in lanes if lane.number in tall] if vehicle.is_tall else sorted(
            lanes, key=lambda lane: (lane.number in tall, lane.number))
        for lane in fitting:
            if lane.takes(vehicle):
                lane.vehicles.append(vehicle)
                break
        else:
            left_behind.append(vehicle)
    return LoadingPlan(lanes, left_behind)


def late_list(bookings, scanned, config):
    """The names that the loudspeaker calls, in columns for the printer at the gate."""
    width = config.get_int("gangway.paper_width")
    names = sorted(name for code, name in bookings.items() if code not in scanned)
    out, line = [], ""
    for name in names:
        if line and len(line) + 2 + len(name) > width:
            out.append(line)
            line = ""
        line = f"{line}, {name}" if line else name
    return out + [line] if line else out

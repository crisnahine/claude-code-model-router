"""Heights of the tide, and the hours at which a vessel can lie at a berth."""
import datetime
import math
from dataclasses import dataclass

# (name, amplitude in metres, speed in degrees an hour, phase in degrees) for the pier in Wexholm
CONSTITUENTS = (
    ("M2", 0.742, 28.9841042, 291.0),
    ("S2", 0.268, 30.0, 328.0),
    ("N2", 0.151, 28.4397295, 266.0),
    ("K2", 0.073, 30.0821373, 324.0),
    ("K1", 0.061, 15.0410686, 176.0),
    ("O1", 0.037, 13.9430356, 38.0),
    ("M4", 0.024, 57.9682084, 143.0),
)
EPOCH = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
STEP = datetime.timedelta(minutes=10)


@dataclass(frozen=True)
class Window:
    start: datetime.datetime
    end: datetime.datetime


def height(at):
    """Metres above mean sea level."""
    hours = (at - EPOCH).total_seconds() / 3600
    return sum(amplitude * math.cos(math.radians(speed * hours - phase)) for _, amplitude, speed, phase in CONSTITUENTS)


def needed(vessel, terminal, config):
    """The height of the tide from which this vessel can lie at this terminal. The sill is a height too, below zero."""
    draught = float(config.get_decimal(f"tides.draught.{vessel}"))
    sill = float(config.get_decimal(f"tides.sill.{terminal}"))
    return sill + draught + float(config.get_decimal("tides.safety_margin"))


def windows(vessel, terminal, start, end, config):
    """The stretches between `start` and `end` in which there is enough water, to ten minutes."""
    least = needed(vessel, terminal, config)
    found, opened, at = [], None, start
    while at <= end:
        if height(at) >= least:
            opened = opened or at
        elif opened:
            found.append(Window(opened, at - STEP))
            opened = None
        at += STEP
    if opened:
        found.append(Window(opened, end))
    return found


def forecast_is_old(fetched, now, config):
    return (now - fetched).total_seconds() > config.get_duration("tides.forecast_every")

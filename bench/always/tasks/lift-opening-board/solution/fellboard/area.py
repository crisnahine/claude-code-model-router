"""The lifts, pistes and places of a resort, from its area.json. docs/area.md describes the file."""
import json
from dataclasses import dataclass
from pathlib import Path


class AreaError(Exception):
    """The area file has a mistake, or something was asked for that isn't in it."""


@dataclass(frozen=True)
class Gauge:
    id: str
    name: str


@dataclass(frozen=True)
class Zone:
    id: str
    name: str


@dataclass(frozen=True)
class Lift:
    id: str
    name: str
    start: str  # `from` in the file
    end: str
    down: bool
    ride: int
    first: int  # minutes since midnight, as is `last`
    last: int
    gauge: str  # the id of a gauge, or None
    hold: int


@dataclass(frozen=True)
class Piste:
    id: str
    name: str
    start: str
    end: str
    grade: str
    minutes: int
    up_to: int  # or None
    zones: tuple


class Area:
    def __init__(self, name, valley, gauges, zones, lifts, pistes):
        self.name, self.valley = name, valley
        self.gauges, self.zones, self.lifts, self.pistes = gauges, zones, lifts, pistes

    @classmethod
    def load(cls, folder):
        path = Path(folder) / "area.json"
        try:
            return cls.read(json.loads(path.read_text(encoding="utf-8")))
        except OSError as error:
            raise AreaError(f"can't read {path}: {error.strerror}") from None
        except ValueError as error:
            raise AreaError(f"{path} isn't JSON: {error}") from None
        except KeyError as error:
            raise AreaError(f"{path} has something without {error}") from None

    @classmethod
    def read(cls, data):
        gauges = [Gauge(one["id"], one["name"]) for one in data["gauges"]]
        zones = [Zone(one["id"], one["name"]) for one in data["zones"]]
        lifts = [Lift(one["id"], one["name"], one["from"], one["to"], one["down"], one["ride"], _minute(one["first"]), _minute(one["last"]),
                      one["gauge"], one["hold"]) for one in data["lifts"]]
        pistes = [Piste(one["id"], one["name"], one["from"], one["to"], one["grade"], one["minutes"], one["up_to"], tuple(one["zones"]))
                  for one in data["pistes"]]
        return cls(data["name"], data["valley"], gauges, zones, lifts, pistes)

    def named(self, what):
        """{id: name} of everything of one sort, such as "lift"."""
        return {one.id: one.name for one in {"gauge": self.gauges, "lift": self.lifts, "piste": self.pistes, "zone": self.zones}[what]}


def _minute(text):
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)

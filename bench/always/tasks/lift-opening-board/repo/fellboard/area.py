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
class Lift:
    id: str
    name: str
    gauge: str  # the id of a gauge, or None


class Area:
    def __init__(self, name, gauges, lifts):
        self.name, self.gauges, self.lifts = name, gauges, lifts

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
        lifts = [Lift(one["id"], one["name"], one["gauge"]) for one in data["lifts"]]
        return cls(data["name"], gauges, lifts)

    def named(self, what):
        """{id: name} of everything of one sort, such as "lift"."""
        return {one.id: one.name for one in {"gauge": self.gauges, "lift": self.lifts}[what]}

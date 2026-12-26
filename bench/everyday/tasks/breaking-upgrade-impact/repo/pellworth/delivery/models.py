"""Slots, stops and vans."""
import datetime as dt
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class Slot:
    code: str  # the day, the hour and the area: 20261116-18-LE3
    day: dt.date
    hour: int
    area: str
    capacity: int
    booked: int = 0

    @property
    def free(self) -> int:
        return max(0, self.capacity - self.booked)


@dataclass(frozen=True)
class Stop:
    order_id: str
    position: Tuple[float, float]
    slot_hour: int
    crates: int = 1


@dataclass
class Van:
    driver_id: int
    plate: str
    crates: int
    chilled: bool = True
    position: Optional[Tuple[float, float]] = None

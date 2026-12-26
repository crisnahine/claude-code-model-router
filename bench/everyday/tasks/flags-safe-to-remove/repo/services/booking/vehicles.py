"""Cars, vans and trailers: what they measure and where they fit."""
from dataclasses import dataclass
from typing import Dict, List, Optional

from flagkit import flags

from services.common.context import RequestContext

STANDARD_HEIGHT_M = 1.90
GAP_M = 0.40

# kind -> (length in metres, height in metres) when the visitor doesn't know the measurements
TYPICAL: Dict[str, tuple] = {
    "motorcycle": (2.3, 1.4),
    "car": (4.6, 1.6),
    "estate": (4.9, 1.6),
    "van": (5.9, 2.3),
    "camper": (6.9, 2.9),
    "car+trailer": (9.5, 1.8),
}


@dataclass
class Vehicle:
    kind: str
    length_m: Optional[float] = None
    height_m: Optional[float] = None
    plate: str = ""

    def length(self) -> float:
        return self.length_m or TYPICAL[self.kind][0]

    def height(self) -> float:
        return self.height_m or TYPICAL[self.kind][1]


def lane_metres(vehicles: List[Vehicle]) -> float:
    """Deck length that the vehicles take, each with the gap behind it."""
    return round(sum(v.length() + GAP_M for v in vehicles), 2)


def problems(ctx: RequestContext, vehicle: Vehicle, deck_height_m: float) -> List[str]:
    """What keeps a vehicle off this sailing, as codes that the shop has texts for."""
    out = []
    if vehicle.kind not in TYPICAL:
        return ["unknown-kind"]
    if vehicle.length_m is not None and not 1.0 <= vehicle.length_m <= 20.0:
        out.append("length-out-of-range")
    if flags.is_on("booking.vehicle-height-check", fallback=True, **ctx.flag_args()):
        if vehicle.height() > deck_height_m:
            out.append("too-high-for-deck")
        elif vehicle.height_m is None and vehicle.kind in ("van", "camper"):
            out.append("height-needed")
    return out


def surcharge_pence(vehicle: Vehicle) -> int:
    """Everything higher than a car goes on the open deck, which costs more to load."""
    return 1450 if vehicle.height() > STANDARD_HEIGHT_M else 0

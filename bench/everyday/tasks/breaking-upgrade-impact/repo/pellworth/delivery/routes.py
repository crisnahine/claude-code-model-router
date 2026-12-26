"""Plans the round of each van."""
import datetime as dt
import math
from typing import Dict, List, Tuple

from pellworth.delivery.models import Stop, Van
from pellworth.infra.caches import REPORTS
from pellworth.infra.local_cache import LocalCache
from pellworth.infra.settings import DAY, DEPOT, HOUR

DISTANCES = LocalCache(most=50_000)
Point = Tuple[float, float]


def distance_km(a: Point, b: Point) -> float:
    """As the crow flies, times what our roads add to that. Asked for the same pairs over and over."""
    pair = (min(a, b), max(a, b))
    known = DISTANCES.get(pair)
    if known is None:
        lat = math.radians((a[0] + b[0]) / 2)
        x = math.radians(b[1] - a[1]) * math.cos(lat)
        y = math.radians(b[0] - a[0])
        known = round(6371 * math.hypot(x, y) * 1.3, 2)
        DISTANCES.set(pair, known, HOUR)
    return known


def order_stops(stops: List[Stop]) -> List[Stop]:
    """Hour by hour, and within an hour always to the nearest stop that is left."""
    out, here = [], DEPOT
    for hour in sorted({stop.slot_hour for stop in stops}):
        left = [stop for stop in stops if stop.slot_hour == hour]
        while left:
            nearest = min(left, key=lambda stop: (distance_km(here, stop.position), stop.order_id))
            left.remove(nearest)
            out.append(nearest)
            here = nearest.position
    return out


def load_vans(stops: List[Stop], vans: List[Van]) -> Dict[int, List[Stop]]:
    """Fill the vans one after the other. A van that can't take the next stop goes, and the next one takes it."""
    rounds: Dict[int, List[Stop]] = {}
    waiting = order_stops(stops)
    for van in vans:
        room = van.crates
        mine = rounds.setdefault(van.driver_id, [])
        while waiting and waiting[0].crates <= room:
            room -= waiting[0].crates
            mine.append(waiting.pop(0))
    if waiting:
        raise ValueError(f"{len(waiting)} stops don't fit in {len(vans)} vans")
    return rounds


def plan(day: dt.date, stops: List[Stop], vans: List[Van]) -> Dict[int, List[Stop]]:
    rounds = load_vans(stops, vans)
    REPORTS.set(f"rounds:{day}", rounds, ttl=7 * DAY)
    return rounds


def roads_changed() -> int:
    """The map was updated, so every distance is worked out again."""
    return DISTANCES.delete_pattern("*")

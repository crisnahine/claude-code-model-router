"""Where the vans are, as the phones of the drivers tell us."""
import datetime as dt
from typing import Dict, List, Optional

from pellworth.infra.caches import COUNTERS, SLOTS
from pellworth.infra.settings import DAY, DRIVER_SEEN_TTL, HOUR


def van_key(driver_id: int) -> str:
    return f"van:{driver_id}"


def positions_came_in(reports: List[Dict]) -> None:
    """The phones send in bursts, so all of a burst goes to the cache in one trip."""
    with SLOTS.pipeline() as pipe:
        for report in reports:
            position = {"lat": float(report["lat"]), "lon": float(report["lon"]), "at": int(report["at"])}
            pipe.set(van_key(report["driver_id"]), position, ttl=DRIVER_SEEN_TTL)


def position(driver_id: int) -> Optional[Dict]:
    return SLOTS.get(van_key(driver_id))


def on_the_road() -> int:
    """How many vans we have heard from in the last two minutes."""
    return len(SLOTS.keys("van:*"))


def delivered(driver_id: int, order_ids: List[str], day: dt.date) -> int:
    """Tick off the orders of a stop. Gives how many the driver has done today."""
    pipe = COUNTERS.pipeline()
    pipe.incr(f"done:{day}:{driver_id}", len(order_ids))
    for order_id in order_ids:
        pipe.set(f"done:{order_id}", driver_id, 3 * DAY)
    return pipe.execute()[0]


def start_of_shift(driver_id: int, vans: List[str]) -> None:
    """Hand the driver the list of vans that are charged, and forget where yesterday ended."""
    with SLOTS.pipeline() as pipe:
        pipe.delete(van_key(driver_id))
        pipe.set(f"choice:{driver_id}", sorted(vans), ttl=HOUR)
        pipe.execute()

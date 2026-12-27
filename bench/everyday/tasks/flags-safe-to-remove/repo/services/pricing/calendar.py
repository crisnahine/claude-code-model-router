"""Seasons, and who counts as a child."""
import datetime as dt
from decimal import Decimal
from typing import Dict

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

SUMMER = ((6, 15), (9, 5))
HOLIDAY_PEAKS = {
    dt.date(2026, 12, 23): Decimal("1.45"),
    dt.date(2026, 12, 24): Decimal("1.45"),
    dt.date(2027, 1, 2): Decimal("1.35"),
    dt.date(2027, 3, 25): Decimal("1.40"),
    dt.date(2027, 3, 29): Decimal("1.40"),
}


def season_factor(day: dt.date, tenant: str, region: str) -> Decimal:
    """The peak calendar has a factor of its own for the days on which everybody travels. Before it there were two
    seasons, and nothing else."""
    if flags.is_on(flag_keys.PEAK_CALENDAR, fallback=True, tenant=tenant, region=region) and day in HOLIDAY_PEAKS:
        return HOLIDAY_PEAKS[day]
    in_summer = SUMMER[0] <= (day.month, day.day) <= SUMMER[1]
    weekend = day.weekday() >= 4
    if in_summer:
        return Decimal("1.25") if weekend else Decimal("1.15")
    return Decimal("1.05") if weekend else Decimal("0.95")


AGE_BANDS: Dict[str, range] = {"infant": range(0, 4), "child": range(4, 16), "adult": range(16, 65)}


def age_band(ctx: RequestContext, age: int, height_cm: int = 0) -> str:
    """By age, or by height where an operator still has a measuring stick at the gangway."""
    if flags.is_on("pricing.child-fares-by-age", fallback=True, **ctx.flag_args()):
        for name, ages in AGE_BANDS.items():
            if age in ages:
                return name
        return "senior"
    if height_cm < 100:
        return "infant"
    return "child" if height_cm < 140 else "adult"

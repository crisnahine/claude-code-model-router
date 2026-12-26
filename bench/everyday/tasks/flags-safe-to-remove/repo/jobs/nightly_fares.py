"""Works out the fares of every route for the next 180 days. Runs at 02:15 UTC."""
import argparse
import datetime as dt
import sys
from decimal import Decimal
from typing import Dict, Iterator, Tuple

from flagkit import flags

from services.common import flag_keys
from services.common.context import TENANTS
from services.pricing.calendar import HOLIDAY_PEAKS, season_factor

DAYS_AHEAD = 180


def days(first: dt.date) -> Iterator[dt.date]:
    return (first + dt.timedelta(days=n) for n in range(DAYS_AHEAD))


def factors(tenant: str, region: str, first: dt.date) -> Dict[dt.date, Decimal]:
    table = {day: season_factor(day, tenant, region) for day in days(first)}
    if flags.is_on(flag_keys.PEAK_CALENDAR, fallback=True, tenant=tenant, region=region):
        # the day before a peak is dearer too, or everybody moves to it
        for peak in HOLIDAY_PEAKS:
            eve = peak - dt.timedelta(days=1)
            if eve in table and eve not in HOLIDAY_PEAKS:
                table[eve] = max(table[eve], Decimal("1.20"))
    return table


def rows(first: dt.date) -> Iterator[Tuple[str, str, str]]:
    for tenant, (_, region) in sorted(TENANTS.items()):
        for day, factor in sorted(factors(tenant, region, first).items()):
            yield tenant, day.isoformat(), f"{factor:.2f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=dt.date.fromisoformat, default=dt.date.today() + dt.timedelta(days=1))
    for row in rows(parser.parse_args().first):
        print("\t".join(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())

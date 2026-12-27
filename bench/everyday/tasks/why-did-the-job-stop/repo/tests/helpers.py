"""A meter, a reading and a database for the tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nightly import database  # noqa: E402
from nightly.meters import Meter  # noqa: E402
from nightly.parse import Reading  # noqa: E402


def meter(number="S-200001", value=50_000, **more):
    return Meter(**{**dict(number=number, area="south", route="S01", digits=5, daily_l=300, last_value_l=value,
                           last_on="2026-03-02", last_kind="read"), **more})


def reading(number="S-200001", value=80_000, note=""):
    return Reading(number, "2026-06-02", value, note)


def filled(*meters):
    con = database.connect(":memory:")
    with con:
        con.executemany("INSERT INTO meters VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", meters)
    return con

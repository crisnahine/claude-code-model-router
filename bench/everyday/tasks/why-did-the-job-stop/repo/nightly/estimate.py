"""The Sunday job: a meter that nobody has read for a long time gets a value from its average use."""
import datetime as dt

from . import AREAS, feeds
from .meters import of_area


def estimate(meter, today):
    """What the counter should show today."""
    days = (today - dt.date.fromisoformat(meter.last_on)).days
    return (meter.last_value_l + days * meter.daily_l) % meter.span_l


def run_estimate(con, run, conf):
    before = (run.today - dt.timedelta(days=conf.after_days)).isoformat()
    for area in AREAS:
        files = feeds.waiting(con, area)
        if files:
            run.info(f"{area}: {len(files)} feed files wait, left out")
            continue
        late = [m for m in of_area(con, area).values() if m.last_on < before and not m.removed_on]
        with con:
            for meter in late:
                value = estimate(meter, run.today)
                con.execute("INSERT INTO readings VALUES (?, ?, ?, ?, 'estimate', 'estimate')",
                            (meter.number, run.today.isoformat(), value, (value - meter.last_value_l) % meter.span_l))
                con.execute("UPDATE meters SET last_value_l = ?, last_on = ?, last_kind = 'estimate' WHERE number = ?",
                            (value, run.today.isoformat(), meter.number))
        run.info(f"{area}: {len(late)} meters estimated")

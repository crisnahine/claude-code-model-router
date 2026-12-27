"""The evaporators are defrosted once a day, and the room gets warm meanwhile. Until it has recovered, its temperature doesn't count."""
from datetime import datetime, timedelta

# As they are set in the controllers, which know nothing but UTC.
STARTS = {"F1": "00:15", "F2": "01:30", "F3": "02:45", "F5": "00:15", "C3": "03:20"}
PORT = timedelta(hours=1)  # ahead of UTC, in summer as well

LASTS = timedelta(minutes=35)
RECOVERS = {"raw tuna": timedelta(minutes=50)}
RECOVERS_OTHERWISE = timedelta(minutes=25)


def times(row):
    """(start, end of the quiet time) by the clocks in the port, or None for a room that isn't defrosted."""
    if row["room"] not in STARTS:
        return None
    start = datetime.strptime(STARTS[row["room"]], "%H:%M") + PORT
    return start.time(), (start + LASTS + RECOVERS.get(row["goods"], RECOVERS_OTHERWISE)).time()


def quiet(row, now):
    found = times(row)
    return found is not None and found[0] <= now.time() < found[1]

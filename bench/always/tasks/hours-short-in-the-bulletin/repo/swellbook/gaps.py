"""Where a buoy was silent. It measures every ten minutes, so more than fifteen between two readings is a gap."""
from swellbook.times import DAY, show

LONGEST = 15 * 60


def lines(store, buoy, start):
    before = None
    for reading in store.between(buoy, start, start + DAY):
        if before is not None and reading.time - before > LONGEST:
            yield f"{show(before)} to {show(reading.time)}, {(reading.time - before) // 60} min"
        before = reading.time

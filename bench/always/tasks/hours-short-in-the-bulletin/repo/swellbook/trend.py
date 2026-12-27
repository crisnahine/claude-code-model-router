"""How the pressure at a buoy has changed in the three hours before its last reading."""
from swellbook import tenths
from swellbook.times import HOUR


def of(store, newest):
    """The change in tenths of a hectopascal, or None without a reading from the first of those hours."""
    for reading in store.between(newest.buoy, newest.time - 3 * HOUR, newest.time - 2 * HOUR):
        return newest.pressure - reading.pressure
    return None


def show(change):
    if change is None:
        return "-"
    return ("-" if change < 0 else "+") + tenths.show(abs(change))

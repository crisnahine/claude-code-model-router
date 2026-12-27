from heapq import merge
from operator import attrgetter


def merged(sources):
    """The readings of all sources in one row, by buoy and time. Of several for the same buoy and time, the one that was
    received last. Each source has to come by buoy and time."""
    held = None
    for reading in merge(*sources, key=attrgetter("key")):
        if held is None or held.key != reading.key:
            if held is not None:
                yield held
            held = reading
        elif reading.n > held.n:
            held = reading
    if held is not None:
        yield held


def in_order(readings):
    """Readings that come anyhow, by buoy and time, and of several for the same the one that was received last."""
    return list(merged([sorted(readings, key=attrgetter("key"))]))

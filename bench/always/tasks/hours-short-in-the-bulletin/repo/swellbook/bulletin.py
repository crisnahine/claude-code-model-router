"""The bulletin of a day: a line for each buoy and hour."""
from itertools import groupby

from swellbook import tenths
from swellbook.times import DAY, HOUR


def lines(store, start):
    yield "buoy hour   n  wave   gust pressure"
    for buoy in store.buoys():
        hours = {hour: list(readings) for hour, readings in
                 groupby(store.between(buoy, start, start + DAY), key=lambda reading: (reading.time - start) // HOUR)}
        for hour in range(24):
            yield _line(buoy, hour, hours.get(hour, []))


def _line(buoy, hour, readings):
    values = "-", "-", "-"
    if readings:
        values = (tenths.show(tenths.mean([reading.wave for reading in readings])),
                  tenths.show(max(reading.gust for reading in readings)),
                  tenths.show(min(reading.pressure for reading in readings)))
    return "{:<4} {:02}   {:>3} {:>5} {:>6} {:>8}".format(buoy, hour, len(readings), *values)

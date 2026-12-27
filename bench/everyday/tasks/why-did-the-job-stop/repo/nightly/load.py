"""Puts the readings of a feed file into the database, batch by batch."""
import sqlite3

from .runlog import Stopped


def usage_litres(meter, reading):
    """The litres that went through the meter since its last value. A new counter starts at zero, and one that was in the
    last tenth of its digits may have gone past the end."""
    if reading.note == "EX":
        return reading.value_l
    used = reading.value_l - meter.last_value_l
    if used < 0 and meter.last_value_l * 10 >= meter.span_l * 9:
        used += meter.span_l
    return used


def batches(readings, size):
    """The readings in the order of their meter numbers, so that two jobs never wait for each other's rows, cut into
    batches of the given size."""
    ordered = sorted(readings, key=lambda reading: reading.meter)
    return [ordered[start:start + size] for start in range(0, len(ordered), size)]


def write_batch(con, feed, number, batch, meters):
    """One transaction: the readings, the new state of their meters and the count of batches."""
    with con:
        con.executemany("INSERT INTO readings (meter, read_on, value_l, usage_l, kind, source) "
                        "VALUES (?, ?, ?, ?, 'read', ?)",
                        [(r.meter, r.read_on, r.value_l, usage_litres(meters[r.meter], r), feed.name) for r in batch])
        con.executemany("UPDATE meters SET last_value_l = ?, last_on = ?, last_kind = 'read' WHERE number = ?",
                        [(r.value_l, r.read_on, r.meter) for r in batch])
        con.execute("UPDATE feeds SET batches_done = ? WHERE name = ?", (number, feed.name))


def load_readings(con, run, feed, readings, meters, size):
    """Load the batches that the database doesn't have yet."""
    todo = batches(readings, size)
    if feed.batches_done:
        run.info(f"{feed.name}: goes on after batch {feed.batches_done}")
    for number, batch in enumerate(todo, 1):
        if number <= feed.batches_done:
            continue
        try:
            write_batch(con, feed, number, batch, meters)
        except sqlite3.Error as exc:
            run.error(f"{feed.name}: batch {number} of {len(todo)} rolled back: {type(exc).__name__}: {exc}")
            raise Stopped from exc
        run.info(f"{feed.name}: batch {number} of {len(todo)} loaded")

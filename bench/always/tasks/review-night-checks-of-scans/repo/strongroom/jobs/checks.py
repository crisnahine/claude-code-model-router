"""Checks the copies that are due, and repairs the damaged ones."""
import time

from strongroom import clock, config
from strongroom.checks import notices, repair, schedule, verify


def night_is_over(moment):
    """The night goes over midnight: it isn't night from its end in the morning to its beginning in the evening."""
    return config.NIGHT_ENDS <= moment.time() < config.NIGHT_BEGINS


def run(conn):
    lines = []
    try:
        for scan in schedule.due(conn):
            if night_is_over(clock.now()):
                break
            result = verify.check(conn, scan, scan["place"])
            if result != verify.GOOD:
                repaired = repair.repair(conn, scan, scan["place"])
                lines.append(notices.line(conn, scan, scan["place"], result, repaired))
            time.sleep(config.PAUSE)
    finally:
        if lines:
            notices.send(conn, lines)

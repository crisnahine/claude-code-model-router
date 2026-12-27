"""Times, as the file has them and as people say them."""
import datetime

from hub.errors import Refused

SHAPE = "%Y-%m-%dT%H:%M"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
CLOSES = 45


def parse(text):
    """A time from the file or from the desk."""
    try:
        time = datetime.datetime.strptime(text, SHAPE)
    except ValueError:
        time = None
    if time is None or write(time) != text:
        raise Refused(f"{text!r} is no time like 2026-11-03T14:50")
    return time


def write(time):
    return time.strftime(SHAPE)


def spoken(text):
    """`4 Nov at 06:10`"""
    time = parse(text)
    return f"{time.day} {MONTHS[time.month - 1]} at {time:%H:%M}"


def ready(state, box):
    """When a box can be loaded."""
    minutes = 150 if box["dangerous"] else 60 if box["cooled"] else 90
    return parse(state["arrivals"][box["arrival"]]["expected"]) + datetime.timedelta(minutes=minutes)


def closing(train):
    return parse(train["departs"]) - datetime.timedelta(minutes=CLOSES)

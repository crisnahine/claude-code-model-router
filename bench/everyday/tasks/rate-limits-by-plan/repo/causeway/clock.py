"""Time is passed in, as whole milliseconds since 1970 in UTC. These functions read it."""
import datetime

SECOND = 1000
MINUTE = 60 * SECOND
DAY = 24 * 60 * MINUTE

_START = datetime.datetime(1970, 1, 1)


def day(now):
    """The date in UTC, as YYYY-MM-DD."""
    return (_START + datetime.timedelta(milliseconds=now)).date().isoformat()


def stamp(now):
    """For the log: 2027-02-03T07:15:02.250Z."""
    moment = _START + datetime.timedelta(milliseconds=now)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def parse(text):
    """The other way round, for files of requests."""
    moment = datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ")
    return (moment - _START) // datetime.timedelta(milliseconds=1)

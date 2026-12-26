"""Moments, as the books write them. The desk writes UTC with a Z, a phone writes its own time and its offset."""
import datetime

UTC = datetime.timezone.utc


def now():
    return datetime.datetime.now(UTC).replace(microsecond=0)


def utc_text(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(moment, minutes):
    """The moment on a clock that is this many minutes ahead of UTC."""
    return moment.astimezone(datetime.timezone(datetime.timedelta(minutes=minutes))).isoformat(timespec="seconds")

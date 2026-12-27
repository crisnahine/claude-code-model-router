"""The time. Tests replace now()."""
import datetime

_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def now():
    """The time as text, in whole seconds."""
    return datetime.datetime.now(datetime.timezone.utc).strftime(_FORMAT)


def after(text, **length):
    """The time that comes `length` after another, such as after(now(), minutes=10). Negative lengths go back."""
    return (datetime.datetime.strptime(text, _FORMAT) + datetime.timedelta(**length)).strftime(_FORMAT)


def for_people(text):
    """2026-11-03T10:15:00Z as "3 November, 10:15"."""
    time = datetime.datetime.strptime(text, _FORMAT)
    return f"{time.day} {time:%B, %H:%M}"

"""The time. Everything asks here, so that a test can set it."""
import datetime as dt

_frozen = None


def now():
    return _frozen or dt.datetime.utcnow().replace(microsecond=0)


def freeze(moment):
    """Tests only. None lets the clock run again."""
    global _frozen
    _frozen = moment


def to_text(moment):
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def days_ago(days):
    return to_text(now() - dt.timedelta(days=days))

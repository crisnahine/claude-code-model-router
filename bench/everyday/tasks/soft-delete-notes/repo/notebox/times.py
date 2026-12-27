"""Times are text in UTC, such as 2026-11-30T08:15:00Z. As text they sort by time, so SQL can compare them."""
import datetime

from notebox.errors import Invalid

FORM = "%Y-%m-%dT%H:%M:%SZ"


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime(FORM)


def check(text, what):
    try:
        return datetime.datetime.strptime(text, FORM).strftime(FORM)
    except (TypeError, ValueError):
        raise Invalid(f"{what} has to be a time in UTC such as 2026-11-30T08:15:00Z, not {text!r}") from None


def days_before(text, days):
    return (datetime.datetime.strptime(text, FORM) - datetime.timedelta(days=days)).strftime(FORM)

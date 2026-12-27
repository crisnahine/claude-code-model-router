"""Days as text, the way the database has them."""
import datetime


def after(day, days):
    """The day so many days after another one."""
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=days)).isoformat()


def checked(text):
    """A day that somebody typed."""
    return datetime.date.fromisoformat(text).isoformat()

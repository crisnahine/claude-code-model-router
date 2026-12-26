"""Days and times of events."""
from datetime import datetime, timezone


def day_of(at):
    return datetime.fromtimestamp(at).strftime("%Y-%m-%d")

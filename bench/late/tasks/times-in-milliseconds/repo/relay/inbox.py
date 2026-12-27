"""Messages of the carriers. Each has its own idea of a time, and none of them will change it."""
from datetime import datetime, timezone


def time_of(message):
    """When it happened. Carriers send `time` as seconds, as milliseconds, or as an ISO text (UTC when it names no zone)."""
    value = message["time"]
    if isinstance(value, str) and not value.replace(".", "", 1).isdigit():
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()
    value = float(value)
    return value / 1000 if value > 1e11 else value


def newest(messages):
    """The latest message; of equals the last one."""
    best = None
    for message in messages:
        if best is None or time_of(message) >= time_of(best):
            best = message
    return best

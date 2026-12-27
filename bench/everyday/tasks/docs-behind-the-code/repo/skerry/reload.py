"""What `skerry reload` can change in a running server.

The listening sockets, the threads and the store are set up once, at start. Everything else is read from the settings for
each request, so a new config file reaches it at once.
"""
from skerry.options import OPTIONS

# Groups whose options are read once, at start, but for those in LIVE.
AT_START = ("server", "metrics")
LIVE = {"server.request_timeout", "server.max_clients"}

# Options of the other groups that are read once too.
FIXED = {"cache.path", "cache.checksum", "fetch.pool_size", "log.path"}


def needs_restart(name):
    if name in LIVE:
        return False
    return name in FIXED or name.partition(".")[0] in AT_START


def plan(old, new):
    """(settings to run with from now on, names that wait for a restart)."""
    waiting = [option.name for option in OPTIONS if old[option.name] != new[option.name] and needs_restart(option.name)]
    running = dict(new)
    for name in waiting:
        running[name] = old[name]
    return running, waiting

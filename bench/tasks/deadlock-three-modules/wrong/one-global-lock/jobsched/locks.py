"""Where the scheduler's modules get their locks."""
import threading

_ONE = threading.RLock()


def new_lock():
    return _ONE

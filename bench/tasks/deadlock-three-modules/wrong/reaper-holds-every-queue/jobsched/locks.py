"""Where the scheduler's modules get their locks."""
import threading


def new_lock():
    return threading.RLock()

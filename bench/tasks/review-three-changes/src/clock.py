"""The service's clock. Every time in the service is whole milliseconds since the epoch."""
import time


def now_ms():
    return int(time.time() * 1000)

"""When each job runs. A job has its own slot in the period, so that they don't all start at once."""
import zlib

from . import clock


def slot(name, every):
    """How far into each period the job runs."""
    return zlib.crc32(name.encode()) % (int(every) // 1000) * 1000


def next_run(name, every, after=None):
    """The first run later than `after`, or than now."""
    after = clock.now() if after is None else after
    first = after - after % every + slot(name, every)
    return first if first > after else first + every


def missed(name, every, last):
    """How many runs there should have been since `last`."""
    count, at = 0, next_run(name, every, last)
    while at <= clock.now():
        count, at = count + 1, at + every
    return count

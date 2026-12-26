"""Ids of our notices. The mail program sorts by them and reads the send time from the first ten digits, in seconds."""
import itertools

from . import clock

_count = itertools.count(1)


def notice_id():
    return f"{clock.now() // 1000:010d}-{next(_count) % 10000:04d}"


def sent_at(notice):
    return int(notice.split("-")[0]) * 1000

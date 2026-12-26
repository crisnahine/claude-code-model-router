"""The one clock of the program."""
import time

source = time.time  # tests put their own here
sleeper = time.sleep


def now():
    return source()


def sleep(duration):
    if duration > 0:
        sleeper(duration)

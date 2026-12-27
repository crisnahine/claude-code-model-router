import asyncio

from snowplant import simclock


def played(test):
    """Runs an async test on the clock that doesn't wait."""
    def run(self):
        simclock.run(test(self))
    run.__name__, run.__doc__ = test.__name__, test.__doc__
    return run


def now():
    return asyncio.get_running_loop().time()


async def settle():
    """Lets everything happen that is due now."""
    for _ in range(50):
        await asyncio.sleep(0)


class Valve:
    """Opens in 4 seconds, shuts in 30, and keeps a diary."""

    def __init__(self):
        self.diary = []

    async def open(self):
        self.diary.append(("opening", now()))
        await asyncio.sleep(4)

    async def shut(self):
        self.diary.append(("shutting", now()))
        await asyncio.sleep(30)
        self.diary.append(("shut", now()))

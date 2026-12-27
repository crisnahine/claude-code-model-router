"""A loop whose clock jumps, and an engineer who does as told."""
import asyncio
import selectors
import unittest


class _Selector(selectors.DefaultSelector):
    """Doesn't wait for the next timer but moves the loop's clock there."""
    loop = None

    def select(self, timeout=None):
        if timeout is None:
            raise RuntimeError("nothing can happen any more, and somebody still waits")
        self.loop.now += max(timeout, 0)
        return super().select(0)


class JumpingLoop(asyncio.SelectorEventLoop):
    """Hours pass in no time. Its time() starts at 0."""

    def __init__(self):
        selector = _Selector()
        selector.loop = self
        self.now = 0.0
        super().__init__(selector)

    def time(self):
        return self.now


class LoopCase(unittest.TestCase):
    def run_loop(self, coroutine):
        loop = JumpingLoop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coroutine)
        finally:
            for _ in range(3):  # what is cancelled can leave something behind
                left = asyncio.all_tasks(loop)
                for task in left:
                    task.cancel()
                loop.run_until_complete(asyncio.gather(*left, return_exceptions=True))
            asyncio.set_event_loop(None)
            loop.close()


class FakeEngineer:
    """Every inspection takes `seconds`, and those of the hoists in `broken` raise."""

    def __init__(self, seconds=60, broken=()):
        self.seconds, self.broken = seconds, set(broken)
        self.calls = []

    async def inspect(self, name):
        self.calls.append(name)
        await asyncio.sleep(self.seconds)
        if name in self.broken:
            raise ValueError(name)

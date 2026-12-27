"""An event loop whose clock jumps to the next thing that is due, so that waiting takes no time."""
import asyncio
import selectors


class _NoWaiting(selectors.DefaultSelector):
    def __init__(self):
        super().__init__()
        self.now = 0.0

    def select(self, timeout=None):
        if timeout is None:
            raise RuntimeError("everybody is waiting, and nothing is due any more")
        self.now += max(timeout, 0.000001)  # a turn of the loop takes a moment, as with a real clock
        return super().select(0)


class Loop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._no_waiting = _NoWaiting()
        super().__init__(self._no_waiting)

    def time(self):
        return self._no_waiting.now


def run(main):
    """Runs a coroutine to its end on such a loop, and returns its result."""
    loop = Loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(main)
    finally:
        asyncio.set_event_loop(None)
        loop.close()

"""An event loop whose clock jumps to the next thing that is due, so a night is over in a moment."""
import asyncio
import selectors


class _NoWaiting(selectors.DefaultSelector):
    def __init__(self):
        super().__init__()
        self.now = 0.0

    def select(self, timeout=None):
        ready = super().select(0)
        if not ready:
            if timeout is None:
                raise RuntimeError("everybody waits, and nothing is due any more")
            self.now += timeout
        return ready


class SimLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._clock = _NoWaiting()
        super().__init__(self._clock)

    def time(self):
        return self._clock.now


def run(coroutine):
    """Like asyncio.run, on a clock that starts at 0 and doesn't wait."""
    loop = SimLoop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coroutine)
    finally:
        asyncio.set_event_loop(None)
        loop.close()

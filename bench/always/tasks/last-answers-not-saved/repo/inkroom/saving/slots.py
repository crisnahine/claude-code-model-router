"""The slots in which saves run. Whoever asks first gets the next free one."""
import asyncio
from collections import deque


class Slots:
    def __init__(self, count):
        self._free = count
        self._waiting = deque()

    async def take(self):
        if self._free:
            self._free -= 1
            return
        turn = asyncio.get_running_loop().create_future()
        self._waiting.append(turn)
        await turn

    def give(self):
        """Hands the slot to whoever waits first, or puts it back."""
        if self._waiting:
            turn = self._waiting.popleft()
            if not turn.done():
                turn.set_result(None)
        else:
            self._free += 1

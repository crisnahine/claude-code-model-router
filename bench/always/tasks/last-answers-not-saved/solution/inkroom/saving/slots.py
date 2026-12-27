"""The slots in which saves run. Whoever asks first gets the next free one."""
from collections import deque


class Slots:
    def __init__(self, count, start):
        self._free = count
        self._start = start  # called with a sheet when it has a slot
        self._waiting = deque()

    def ask(self, sheet):
        self._waiting.append(sheet)
        self._fill()

    def give(self):
        """Puts a slot back, and it goes on to whoever waits first."""
        self._free += 1
        self._fill()

    def _fill(self):
        while self._free and self._waiting:
            self._free -= 1
            self._start(self._waiting.popleft())

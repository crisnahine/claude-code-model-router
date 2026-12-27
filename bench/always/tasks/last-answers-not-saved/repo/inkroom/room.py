"""One exam room: who writes in it, from when until when."""
import asyncio

from .saving import Saver

WAITING, OPEN, OVER = "waiting", "open", "over"


class NotNow(Exception):
    """The room isn't open, or this candidate isn't in it."""


class Room:
    """Candidates write from open() until they hand in, or until the time is up."""

    def __init__(self, paper, candidates, archive, delay=3.0, slots=4):
        self.paper = paper
        self.candidates = list(candidates)
        self.state = WAITING
        self.received = {}  # candidate: number of answers in the archive, once they have handed in
        self._saver = Saver(archive, delay, slots)
        self._end = None

    def open(self):
        """Lets the candidates write, and collects the sheets when the time is up."""
        if self.state != WAITING:
            raise NotNow(f"the room is {self.state}")
        self.state = OPEN
        self._end = asyncio.ensure_future(self._collect_later())

    def answer(self, candidate, item, text):
        self._check(candidate)
        self._saver.change(candidate, item, self.paper.check(item, text))

    async def hand_in(self, candidate):
        """Closes a sheet. Returns the number of answers when the archive has it."""
        self._check(candidate)
        self.received[candidate] = await self._saver.hand_in(candidate)
        return self.received[candidate]

    async def shut(self):
        """Ends the exam at once, whatever the clock says, and returns when every sheet is in the archive."""
        if self._end is not None and self._end is not asyncio.current_task():
            self._end.cancel()
        self.state = OVER
        await self._saver.close()

    async def _collect_later(self):
        await asyncio.sleep(self.paper.minutes * 60)
        await self.shut()

    def _check(self, candidate):
        if candidate not in self.candidates:
            raise NotNow(f"{candidate} isn't in this room")
        if self.state != OPEN:
            raise NotNow(f"the room is {self.state}")

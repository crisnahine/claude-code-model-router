"""Saves the sheets of a room while the candidates write.

Each save is a task of its own, and no caller's task ever does any saving: a caller waits for a future and can go away.
A sheet has a timer, or it is in hand (waits for a slot or is being saved), or there is nothing to do for it. _next() sees
to that, and is called whenever something has changed."""
import asyncio

from ..archive import ArchiveBusy
from .pauses import pause
from .sheet import Sheet
from .slots import Slots


class SheetClosed(Exception):
    """The candidate has handed in, or the room has closed."""


class Saver:
    def __init__(self, archive, delay=3.0, slots=4):
        self._archive = archive
        self._delay = delay
        self._loop = asyncio.get_running_loop()
        self._slots = Slots(slots, self._start)
        self._sheets = {}
        self._tasks = set()
        self._closing = False

    def change(self, candidate, item, text):
        """Takes a new text for an item. The sheet is saved `delay` seconds later."""
        sheet = self._sheet(candidate)
        if sheet.closed or self._closing:
            raise SheetClosed(candidate)
        sheet.write(item, text, self._loop.time())
        self._next(sheet)

    async def hand_in(self, candidate):
        """Closes the sheet and returns the number of its answers when the archive has them all."""
        sheet = self._sheet(candidate)
        self._shut(sheet)
        await self._saved(sheet)
        return len(sheet.answers)

    async def close(self):
        """Closes all sheets and returns when everything is saved."""
        self._closing = True
        sheets = list(self._sheets.values())
        for sheet in sheets:
            self._shut(sheet)
        for sheet in sheets:
            await self._saved(sheet)
        if self._tasks:
            await asyncio.wait(self._tasks)

    def _sheet(self, candidate):
        if candidate not in self._sheets:
            self._sheets[candidate] = Sheet(candidate)
        return self._sheets[candidate]

    def _shut(self, sheet):
        sheet.closed = True
        if not sheet.pausing:
            sheet.stop_timer()
        self._next(sheet)

    async def _saved(self, sheet):
        """Returns when the archive has all changes of a sheet."""
        if sheet.saved < sheet.changes:
            caller = self._loop.create_future()
            sheet.callers.append(caller)
            await caller

    def _next(self, sheet):
        """Sets the timer of a sheet that has something to save, or asks for a slot if it is due."""
        if sheet.oldest is None or sheet.in_hand or sheet.timer is not None:
            return
        due = sheet.oldest + self._delay
        if sheet.closed or due <= self._loop.time():
            self._ask(sheet)
        else:
            sheet.timer = self._loop.call_at(due, self._ask, sheet)

    def _ask(self, sheet):
        sheet.timer, sheet.pausing, sheet.in_hand = None, False, True
        self._slots.ask(sheet)

    def _start(self, sheet):
        task = self._loop.create_task(self._save(sheet))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _save(self, sheet):
        # Nothing else runs between here and the start of the save, so later changes are left for the next one.
        oldest, sheet.oldest = sheet.oldest, None
        changes = sheet.changes
        try:
            await self._archive.save(sheet.candidate, dict(sheet.answers))
        except ArchiveBusy:
            sheet.oldest = oldest
            sheet.busy += 1
            sheet.pausing = True
            sheet.timer = self._loop.call_later(pause(sheet.busy), self._ask, sheet)
        else:
            sheet.saved, sheet.busy = changes, 0
            if sheet.saved == sheet.changes:
                self._tell(sheet)
        sheet.in_hand = False
        self._slots.give()  # first, since this sheet only begins to wait now
        self._next(sheet)

    @staticmethod
    def _tell(sheet):
        for caller in sheet.callers:
            if not caller.done():
                caller.set_result(None)
        sheet.callers.clear()

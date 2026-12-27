"""Saves the sheets of a room while the candidates write."""
import asyncio

from ..archive import ArchiveBusy
from .pauses import pauses
from .sheet import Sheet
from .slots import Slots


class SheetClosed(Exception):
    """The candidate has handed in, or the room has closed."""


class Saver:
    def __init__(self, archive, delay=3.0, slots=4):
        self._archive = archive
        self._delay = delay
        self._slots = Slots(slots)
        self._sheets = {}
        self._closing = False

    def change(self, candidate, item, text):
        """Takes a new text for an item. The sheet is saved `delay` seconds later."""
        sheet = self._sheet(candidate)
        if sheet.closed or self._closing:
            raise SheetClosed(candidate)
        sheet.write(item, text)
        if not sheet.unsaved:
            sheet.unsaved = True
            sheet.timer = asyncio.get_running_loop().call_later(self._delay, self._due, sheet)

    async def hand_in(self, candidate):
        """Closes the sheet and returns the number of its answers when the archive has them all."""
        sheet = self._sheet(candidate)
        sheet.closed = True
        sheet.stop_timer()
        if sheet.unsaved:
            await self._save(sheet)
        return len(sheet.answers)

    async def close(self):
        """Closes all sheets and returns when everything is saved."""
        self._closing = True
        for sheet in self._sheets.values():
            sheet.stop_timer()
        await asyncio.gather(*(sheet.task for sheet in self._sheets.values() if sheet.task))

    def _sheet(self, candidate):
        if candidate not in self._sheets:
            self._sheets[candidate] = Sheet(candidate)
        return self._sheets[candidate]

    def _due(self, sheet):
        sheet.timer = None
        sheet.task = asyncio.ensure_future(self._save(sheet))

    async def _save(self, sheet):
        await self._slots.take()
        for pause in pauses():
            try:
                await self._archive.save(sheet.candidate, sheet.answers)
                break
            except ArchiveBusy:
                await asyncio.sleep(pause)
        self._slots.give()
        sheet.unsaved = False

import asyncio

from inkroom.archive import ArchiveBusy
from inkroom.paper import Item, Paper

PAPER = Paper("T-1", "Test paper", 10, {"1": Item("1", "gap", 12), "2": Item("2", "text", 200)})


class SlowArchive:
    """Takes its time for each save, and refuses the ones whose number is in `busy`, counting from 1."""

    def __init__(self, seconds=1.0, busy=()):
        self.seconds, self.busy = seconds, set(busy)
        self.saves, self.sheets = [], {}

    async def save(self, candidate, sheet):
        self.saves.append((round(asyncio.get_running_loop().time(), 1), candidate))
        number = len(self.saves)
        await asyncio.sleep(self.seconds)
        if number in self.busy:
            raise ArchiveBusy("try again")
        self.sheets[candidate] = dict(sheet)

"""One snow gun. docs/guns.md says what a run is and how it may end."""
import asyncio


class Gun:
    def __init__(self, name, house, valve, water, air, urgent=False):
        self.name, self.house, self.valve = name, house, valve
        self.water, self.air, self.urgent = water, air, urgent
        self._one_run = asyncio.Lock()

    async def run(self, minutes):
        async with self._one_run:
            grant = await self.house.draw(self.name, self.water, self.air, urgent=self.urgent)
            try:
                await self.valve.open()
                await asyncio.sleep(minutes * 60)
            finally:
                try:
                    await _to_its_end(self.valve.shut())
                finally:
                    grant.give_back()


async def _to_its_end(work):
    """Awaits work that nobody may interrupt. A cancellation that comes meanwhile goes through afterwards."""
    task, stopped = asyncio.ensure_future(work), False
    while not task.done():
        try:
            await asyncio.wait([task])
        except asyncio.CancelledError:
            stopped = True
    error = task.exception()
    if stopped:
        raise asyncio.CancelledError
    if error:
        raise error

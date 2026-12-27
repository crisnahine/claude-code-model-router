"""The runs of one night, side by side. docs/plan.md says how a night goes and what stops it."""
import asyncio
from dataclasses import dataclass

from snowplant.errors import PlantError


@dataclass(frozen=True)
class Run:
    gun: str
    after: float  # seconds from the beginning of the night
    minutes: float


class Night:
    def __init__(self, house, guns, runs):
        self.house = house
        self.guns = {gun.name: gun for gun in guns}
        self.runs = list(runs)
        self._tasks = []

    async def run(self):
        """How each run went, in the order of the plan."""
        self._tasks = [asyncio.ensure_future(self._one(run)) for run in self.runs]
        await asyncio.wait(self._tasks)
        return ["stopped" if task.cancelled() else task.result() for task in self._tasks]

    async def _one(self, run):
        await asyncio.sleep(run.after)
        try:
            await self.guns[run.gun].run(run.minutes)
        except PlantError as error:
            return f"failed: {type(error).__name__}"
        return "done"

    async def stop(self):
        going = [task for task in self._tasks if not task.done()]
        for task in going:
            task.cancel()
        if going:
            await asyncio.wait(going)
        await self.house.close()

import asyncio
import unittest

from snowplant.errors import ValveError
from snowplant.gun import Gun
from snowplant.night import Night, Run
from snowplant.pumphouse import PumpHouse
from tests.helpers import Valve, now, played, settle


class BrokenValve(Valve):
    async def open(self):
        await super().open()
        raise ValveError("frozen")


class Runs(unittest.TestCase):
    @played
    async def test_one_run(self):
        house, valve = PumpHouse(100, 50), Valve()
        await Gun("G01", house, valve, 30, 9).run(10)
        self.assertEqual([what for what, _ in valve.diary], ["opening", "shutting", "shut"])
        self.assertAlmostEqual(now(), 634, places=3)
        self.assertEqual(house.in_use, (0, 0))

    @played
    async def test_one_run_at_a_time(self):
        house, valve = PumpHouse(100, 50), Valve()
        gun = Gun("G01", house, valve, 30, 9)
        await asyncio.gather(gun.run(1), gun.run(2))
        self.assertEqual([what for what, _ in valve.diary], ["opening", "shutting", "shut"] * 2)

    @played
    async def test_stopped_while_it_snows(self):
        house, valve = PumpHouse(100, 50), Valve()
        run = asyncio.ensure_future(Gun("G01", house, valve, 30, 9).run(10))
        await asyncio.sleep(60)
        run.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await run
        self.assertEqual(valve.diary[-1][0], "shut")


class Nights(unittest.TestCase):
    @played
    async def test_a_night(self):
        house = PumpHouse(100, 50)
        guns = [Gun("G01", house, Valve(), 30, 9), Gun("G02", house, BrokenValve(), 30, 9)]
        night = Night(house, guns, [Run("G01", 0, 10), Run("G02", 60, 10), Run("G01", 1200, 5)])
        self.assertEqual(await night.run(), ["done", "failed: ValveError", "done"])

    @played
    async def test_stop(self):
        house, valve = PumpHouse(100, 50), Valve()
        night = Night(house, [Gun("G01", house, valve, 30, 9)], [Run("G01", 0, 10), Run("G01", 900, 10)])
        going = asyncio.ensure_future(night.run())
        await asyncio.sleep(700)
        await night.stop()
        await settle()
        self.assertEqual(going.result(), ["done", "stopped"])


if __name__ == "__main__":
    unittest.main()

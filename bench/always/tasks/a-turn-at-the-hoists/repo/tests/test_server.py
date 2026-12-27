import asyncio

from quaydesk import app
from tests.helpers import LoopCase


class Tablet:
    """One end of a connection. What it gets is in `got`."""

    def __init__(self, server, *lines):
        self.reader, self.got = asyncio.StreamReader(), []
        self.send(*lines)
        self.task = asyncio.ensure_future(server.connection(self.reader, self))

    def send(self, *lines):
        for line in lines:
            self.reader.feed_data(line.encode() + b"\n")

    def write(self, data):
        self.got += data.decode().split("\n")[:-1]

    def close(self):
        pass


class Connections(LoopCase):
    def day(self, steps, every=2):
        hoists, server = app.make({"hoists": [["north", 12]], "inspection_every": every, "inspection_limit": 600})

        async def run():
            await steps(server)
            await asyncio.sleep(1)
        self.run_loop(run())

    def test_a_crew_lands(self):
        async def steps(server):
            tablet = Tablet(server, "HELLO SG-1", "TURN 3.5")
            await asyncio.sleep(1)
            self.assertEqual(tablet.got, ["GO north"])
            tablet.send("DONE")
            await asyncio.sleep(1)
            tablet.send("TURN 40", "FISH")
            await asyncio.sleep(1)
            self.assertEqual(sorted(tablet.got[1:]), ["BYE", "NO heavy", "NO unclear"])
        self.day(steps)

    def test_the_engineer_is_asked(self):
        async def steps(server):
            engineer = Tablet(server, "HELLO engineer")
            crew = Tablet(server, "HELLO SG-1", "TURN 3")
            await asyncio.sleep(1)
            crew.send("DONE")
            await asyncio.sleep(1)
            self.assertEqual(engineer.got, ["INSPECT north"])
            other = Tablet(server, "HELLO SG-2", "TURN 3 LIVE")
            await asyncio.sleep(1)
            self.assertEqual(other.got, [])
            engineer.send("GOOD north")
            await asyncio.sleep(1)
            self.assertEqual(other.got, ["GO north"])
        self.day(steps, every=1)

"""The connections of the tablets. docs/protocol.md says what goes back and forth."""
import asyncio
import contextlib

from quaydesk.errors import NoTurn

PATIENCE = 3 * 60 * 60


class Server:
    def __init__(self, hoists, engineer):
        self.hoists = hoists
        self.engineer = engineer

    async def connection(self, reader, writer):
        def say(line):
            writer.write(line.encode() + b"\n")

        try:
            hello, _, who = (await reader.readline()).decode("utf-8", "replace").strip().partition(" ")
            if hello != "HELLO" or not who:
                say("NO unclear")
            elif who == "engineer":
                await self.listen_to_engineer(reader, say)
            else:
                await Crew(self.hoists, who, say).listen(reader)
        finally:
            writer.close()

    async def listen_to_engineer(self, reader, say):
        self.engineer.connected(say)
        async for line in reader:
            word, _, name = line.decode("utf-8", "replace").strip().partition(" ")
            if word in ("GOOD", "BROKEN"):
                self.engineer.answers(word, name)
            elif word == "REPAIRED":
                with contextlib.suppress(KeyError):
                    self.hoists.repaired(name)
            else:
                say("NO unclear")


class Crew:
    """One vessel's connection."""

    def __init__(self, hoists, vessel, say):
        self.hoists, self.vessel, self.say = hoists, vessel, say
        self.landing = None  # the task that waits for a hoist and then keeps it
        self.done = None

    async def listen(self, reader):
        try:
            async for line in reader:
                self.take(line.decode("utf-8", "replace").split())
        finally:
            self.leave()

    def take(self, words):
        if words[:1] == ["TURN"] and self.under_way():
            self.say("NO already")
        elif words[:1] == ["TURN"] and len(words) in (2, 3) and words[2:] in ([], ["LIVE"]) and _tonnes(words[1]):
            self.done = asyncio.Event()
            self.landing = asyncio.get_running_loop().create_task(self.land(_tonnes(words[1]), len(words) == 3))
        elif words == ["DONE"] and self.under_way():
            self.done.set()
        elif words == ["LEAVE"] and self.under_way():
            self.leave()
        else:
            self.say("NO unclear")

    def under_way(self):
        return self.landing is not None and not self.landing.done()

    def leave(self):
        if self.under_way():
            self.landing.cancel()

    async def land(self, load, live):
        try:
            async with self.hoists.turn(self.vessel, load, live=live, patience=PATIENCE) as name:
                self.say(f"GO {name}")
                await self.done.wait()
            self.say("BYE")
        except NoTurn as error:
            self.say(f"NO {error.word}")
        except asyncio.CancelledError:
            self.say("BYE")
            raise


def _tonnes(word):
    """The number, or 0 if it isn't a load."""
    try:
        load = float(word)
    except ValueError:
        return 0
    return load if 0 < load < 1000 else 0

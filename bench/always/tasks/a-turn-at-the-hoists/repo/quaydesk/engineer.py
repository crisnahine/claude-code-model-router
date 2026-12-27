"""The harbour's engineer, who has a tablet too. docs/protocol.md says what goes back and forth."""
import asyncio


class Broken(Exception):
    """A hoist didn't pass its inspection."""


class Engineer:
    def __init__(self):
        self.say = None  # sends a line to the engineer's tablet, while there is a connection
        self.asked = {}  # hoist -> the future that waits for the answer

    async def inspect(self, name):
        """Comes back when the engineer says that the hoist is good, and raises Broken when it isn't."""
        self.asked[name] = asyncio.get_running_loop().create_future()
        try:
            if self.say:
                self.say(f"INSPECT {name}")
            await self.asked[name]
        finally:
            del self.asked[name]

    def connected(self, say):
        self.say = say
        for name in self.asked:
            say(f"INSPECT {name}")

    def answers(self, word, name):
        future = self.asked.get(name)
        if future is None or future.done():
            return
        if word == "GOOD":
            future.set_result(None)
        else:
            future.set_exception(Broken(name))

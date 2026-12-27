"""Speaks with the tablets. Each connection is one task; it ends when the tablet goes away."""
import asyncio

from . import protocol
from .paper import WrongAnswer
from .room import NotNow
from .saving import SheetClosed


class Tablet:
    """One connection."""

    def __init__(self, room, reader, writer):
        self.room, self.reader, self.writer = room, reader, writer
        self.candidate = None
        self._handing_in = None

    async def serve(self):
        try:
            while True:
                raw = await self.reader.readline()
                if not raw:
                    return
                try:
                    kind, fields = protocol.read(raw)
                    await getattr(self, f"on_{kind}")(**fields)
                except (protocol.BadLine, WrongAnswer, NotNow) as error:
                    await self.say(error=str(error))
                except SheetClosed:
                    await self.say(error="handed in already")
        except ConnectionError:
            pass
        finally:
            # Nobody is left to hear about it.
            if self._handing_in is not None:
                self._handing_in.cancel()
            self.writer.close()

    async def say(self, **fields):
        self.writer.write(protocol.line(**fields))
        await self.writer.drain()

    async def on_hello(self, candidate):
        if candidate not in self.room.candidates:
            raise NotNow(f"{candidate} isn't in this room")
        self.candidate = candidate
        await self.say(paper=self.room.paper.title, items=list(self.room.paper.items))

    async def on_answer(self, item, text):
        self.room.answer(self._known(), item, text)
        await self.say(noted=item)

    async def on_hand_in(self):
        candidate = self._known()
        if self._handing_in is None or self._handing_in.done():
            self._handing_in = asyncio.ensure_future(self._hand_in(candidate))

    async def on_ping(self):
        await self.say(pong=True)

    async def _hand_in(self, candidate):
        try:
            await self.say(handed_in=await self.room.hand_in(candidate))
        except (NotNow, ConnectionError) as error:
            await self.say(error=str(error))

    def _known(self):
        if self.candidate is None:
            raise NotNow("say hello first")
        return self.candidate


async def serve(room, host, port):
    """Opens the room to the tablets until it is over."""
    async def tablet(reader, writer):
        await Tablet(room, reader, writer).serve()

    server = await asyncio.start_server(tablet, host, port, limit=protocol.LONGEST_LINE)
    room.open()
    async with server:
        while room.state != "over":
            await asyncio.sleep(1)
    await room.shut()

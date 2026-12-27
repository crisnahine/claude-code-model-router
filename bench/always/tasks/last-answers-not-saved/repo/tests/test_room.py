import asyncio
import json
import tempfile
import unittest

from inkroom import paper, protocol
from inkroom.archive import ArchiveBusy, FolderArchive
from inkroom.room import NotNow, Room
from inkroom.saving import SheetClosed
from inkroom.server import Tablet
from tests import clock
from tests.helpers import PAPER, SlowArchive


class InTheRoom(unittest.TestCase):
    def test_from_open_to_the_end(self):
        async def exam():
            room = Room(PAPER, ["a", "b"], SlowArchive())
            with self.assertRaises(NotNow):
                room.answer("a", "1", "early")
            room.open()
            room.answer("a", "1", "one")
            await asyncio.sleep(60)
            self.assertEqual(1, await room.hand_in("a"))
            with self.assertRaises(SheetClosed):
                room.answer("a", "1", "late")
            await asyncio.sleep(9 * 60 + 5)
            with self.assertRaises(NotNow):
                room.answer("b", "1", "late")
            return room

        room = clock.run(exam())
        self.assertEqual(({"a": 1}, "over"), (room.received, room.state))

    def test_answers_are_checked(self):
        self.assertEqual("on the way", PAPER.check("1", " on  the\nway "))
        self.assertEqual("Dear  Sir,\n", PAPER.check("2", "Dear  Sir,\r\n"))
        for item, text in (("9", "x"), ("1", "x" * 13), ("1", None)):
            with self.assertRaises(paper.WrongAnswer):
                PAPER.check(item, text)

    def test_who_is_in_the_room(self):
        async def exam():
            room = Room(PAPER, ["a"], SlowArchive())
            room.open()
            with self.assertRaises(NotNow):
                room.answer("z", "1", "one")
            await room.shut()

        clock.run(exam())


class Wire:
    """The tablet's end of a connection."""

    def __init__(self):
        self.lines, self.closed = [], False

    def write(self, data):
        self.lines.append(json.loads(data))

    async def drain(self):
        pass

    def close(self):
        self.closed = True


class OnTheWire(unittest.TestCase):
    def test_a_tablet(self):
        async def exam():
            room, wire, reader = Room(PAPER, ["a"], SlowArchive()), Wire(), asyncio.StreamReader()
            room.open()
            serving = asyncio.ensure_future(Tablet(room, reader, wire).serve())
            for fields in ({"do": "answer", "item": "1", "text": "x"}, {"do": "hello", "candidate": "a"}, {"do": "dance"},
                           {"do": "answer", "item": "1", "text": "one"}, {"do": "hand_in"}, {"do": "ping"}):
                reader.feed_data(protocol.line(**fields))
            await asyncio.sleep(5)
            reader.feed_data(protocol.line(do="answer", item="1", text="late"))
            reader.feed_eof()
            await serving
            await room.shut()
            return wire

        wire = clock.run(exam())
        self.assertEqual([{"error": "say hello first"}, {"paper": "Test paper", "items": ["1", "2"]}, {"error": "no such request"},
                          {"noted": "1"}, {"pong": True}, {"handed_in": 1}, {"error": "handed in already"}], wire.lines)
        self.assertTrue(wire.closed)

    def test_bad_lines(self):
        for raw in (b"hello", b"[]", b'{"do": "hello"}', b'{"do": "answer", "item": "1", "text": 5}', b"\xff"):
            with self.assertRaises(protocol.BadLine):
                protocol.read(raw)


class InTheFolder(unittest.TestCase):
    def test_a_sheet_goes_there_and_back(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = FolderArchive(folder)
            for sheet in ({"1": "eins"}, {"1": "zwei", "2": "Schöne Grüße"}):
                asyncio.run(archive.save("a", sheet))
            self.assertEqual(({"1": "zwei", "2": "Schöne Grüße"}, None, ["a"]), (archive.load("a"), archive.load("b"), archive.candidates()))
            with self.assertRaises(ArchiveBusy):
                asyncio.run(FolderArchive(folder + "/gone").save("a", {}))

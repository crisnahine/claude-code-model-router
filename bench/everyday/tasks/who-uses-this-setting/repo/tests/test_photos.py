import struct
import tempfile
import unittest

from common import limits
from common.queue import Queue
from common.settings import Settings
from common.store import Store
from common.web import Refused
from services.albums.worker import pages
from services.intake.checks import dimensions, inspect, kind_of
from services.press.worker import machine_for


def png(width, height, filler=0):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height) + b"\x00" * filler


class Checks(unittest.TestCase):
    settings = Settings({"uploads": {"max_mb": 0.001, "types": ["png", "jpeg"], "smallest_px": 100}}, {})

    def refusal(self, content):
        with self.assertRaises(Refused) as caught:
            inspect(content, self.settings)
        return caught.exception.status, caught.exception.code

    def test_a_good_photo(self):
        self.assertEqual("png", inspect(png(400, 300), self.settings))

    def test_what_we_turn_away(self):
        self.assertEqual((413, "too_large"), self.refusal(png(400, 300, filler=1100)))
        self.assertEqual((415, "unknown_kind"), self.refusal(b"GIF89a" + b"\x00" * 40))
        self.assertEqual((422, "too_small"), self.refusal(png(400, 99)))

    def test_kinds_go_by_content(self):
        self.assertEqual("heic", kind_of(b"\x00\x00\x00\x18ftypheic"))
        self.assertEqual("", kind_of(b"photo.jpg"))

    def test_the_size_of_a_jpeg(self):
        jpeg = b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08" + struct.pack(">HH", 480, 640) + b"\x03" + b"\x00" * 12
        self.assertEqual((640, 480), dimensions(jpeg, "jpeg"))


class Limits(unittest.TestCase):
    def test_a_picture_keeps_its_shape(self):
        self.assertEqual((200, 100), limits.fit(4000, 2000, 200))
        self.assertEqual((90, 40), limits.fit(90, 40, 200))

    def test_sizes_for_people(self):
        self.assertEqual(["900 bytes", "1.5 kB", "2.0 GB"], [limits.readable(n) for n in (900, 1536, 2 * 1024 ** 3)])


class House(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = Settings({"store": {"root": folder.name + "/photos", "queues": folder.name + "/queues"},
                                  "press": {"machines": ["matt"]}}, {})

    def test_a_photo_can_be_found_again(self):
        store = Store(self.settings)
        photo = store.add("c7", "beach.png", "png", b"123", source="web")
        self.assertEqual([photo], list(store.photos("c7")))
        self.assertEqual((3, "beach.png"), (store.size(photo), store.about(photo)["name"]))
        store.remove(photo)
        self.assertEqual([], list(store.photos()))

    def test_the_oldest_message_comes_first(self):
        queue = Queue(self.settings, "proofs")
        queue.put(photo="a")
        queue.put(photo="b")
        message, confirm = queue.take()
        confirm()
        self.assertEqual(("a", 1), (message["photo"], len(queue)))

    def test_a_finish_has_its_machine(self):
        self.assertEqual("matt", machine_for({"finish": "matt"}, self.settings))
        with self.assertRaises(ValueError):
            machine_for({"finish": "silk"}, self.settings)


class Albums(unittest.TestCase):
    def test_the_fuller_pages_are_in_the_middle(self):
        self.assertEqual([["a"], ["b", "c"], ["d"]], pages(list("abcd"), 3))
        self.assertEqual(8, len(pages(list(range(20)), 8)))


if __name__ == "__main__":
    unittest.main()

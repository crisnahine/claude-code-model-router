import unittest

from kit.errors import Invalid, NotFound, Refused
from services.documents.blobs import Blobs
from services.documents.service import create
from tests.helpers import Clock, staff, tenant, trail


class DocumentsTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.blobs = Blobs()
        self.documents = create(":memory:", trail(), self.blobs, clock=self.clock)
        self.office = staff("agent")
        self.letter = self.documents.upload(tenant("T-2001"), "T-2001", "Letter to Dr Okonjo.PDF", b"%PDF-1.7 hello")

    def test_a_document(self):
        self.assertEqual(self.documents.download(self.office, self.letter),
                         ("Letter to Dr Okonjo.PDF", b"%PDF-1.7 hello"))
        self.assertEqual(self.documents.documents(tenant("T-2001"), "T-2001")[0]["type"], "pdf")
        with self.assertRaises(Refused):
            self.documents.download(tenant("T-2002"), self.letter)
        with self.assertRaises(Invalid):
            self.documents.upload(self.office, "T-2001", "setup.exe", b"MZ")

    def test_a_link(self):
        token = self.documents.share(tenant("T-2001"), self.letter, days=2)
        self.assertEqual(self.documents.open_link(token, "r1")[1], b"%PDF-1.7 hello")
        self.clock.move(days=2)
        with self.assertRaises(Refused):
            self.documents.open_link(token, "r1")

    def test_deleting(self):
        self.documents.hold(self.office, self.letter, True)
        with self.assertRaises(Refused):
            self.documents.delete(self.office, self.letter)
        self.documents.hold(self.office, self.letter, False)
        self.documents.delete(self.office, self.letter)
        with self.assertRaises(NotFound):
            self.documents.download(self.office, self.letter)
        self.assertEqual(self.blobs.files, {})

    def test_the_purge(self):
        self.clock.move(days=10)
        self.documents.upload(self.office, "T-2002", "new.png", b"png")
        self.assertEqual(self.documents.purge(self.office, 5), 1)
        self.assertEqual(len(self.documents.documents(self.office, "T-2002")), 1)


if __name__ == "__main__":
    unittest.main()

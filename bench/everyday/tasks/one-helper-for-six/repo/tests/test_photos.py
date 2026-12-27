import unittest

from cairn import photos
from tests.helpers import photo


class Photos(unittest.TestCase):
    def test_file_name(self):
        self.assertEqual(photos.file_name(photo(2, "The ford after rain", walk=14)), "14-the-ford-after-rain-2.jpg")

    def test_photos_with_the_same_caption_differ_by_number(self):
        self.assertNotEqual(photos.file_name(photo(1)), photos.file_name(photo(2)))

    def test_figure(self):
        text = photos.figure(photo(caption='The "bridge"'), up="../")
        self.assertIn('alt="The &quot;bridge&quot;"', text)
        self.assertIn("(Photo: Hanne Tveit, 2026)", text)
        self.assertEqual(text.count("../photos/"), 2)

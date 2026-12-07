"""Tests for the records."""
import unittest

from media.models import Asset, Album


class AssetTest(unittest.TestCase):
    def test_round_trip(self):
        asset = Asset.from_dict({"asset_id": "ass_1", "unknown": 1})
        self.assertEqual(Asset.from_dict(asset.to_dict()), asset)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Asset("ass_1").is_final())


class AlbumTest(unittest.TestCase):
    def test_round_trip(self):
        album = Album.from_dict({"album_id": "alb_1", "unknown": 1})
        self.assertEqual(Album.from_dict(album.to_dict()), album)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Album("alb_1").is_final())


if __name__ == "__main__":
    unittest.main()

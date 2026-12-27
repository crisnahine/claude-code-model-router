import unittest

from fellboard.area import Area, AreaError
from tests.helpers import DATA, area_data


class Loading(unittest.TestCase):
    def test_names(self):
        area = Area.load(DATA)
        self.assertEqual(area.name, "Skarnfell")
        self.assertEqual(area.named("lift")["crow"], "Crow Chair")
        self.assertEqual(area.named("gauge"), {"ridge": "Ridge", "saddle": "Saddle", "summit": "Summit"})

    def test_mistakes(self):
        data = area_data()
        del data["lifts"]
        with self.assertRaises(KeyError):
            Area.read(data)
        with self.assertRaises(AreaError):
            Area.load(DATA / "nowhere")


if __name__ == "__main__":
    unittest.main()

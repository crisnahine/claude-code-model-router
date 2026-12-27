import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from flies.cli import main
from flies.errors import DataError
from flies.planning import plan
from flies.sheet import text

BARS = """bar,position_cm,drive,limit_kg,cradle,use,house_load_kg,house_depth_cm
1,20,counterweight,250,20,house,50,10
2,60,counterweight,250,20,free,,
3,80,counterweight,250,9,free,,
4,100,counterweight,250,20,free,,
5,160,motor,500,,free,,
"""
STOCK = """item,weight_g,needs
bond,100,
clamp,400,
pipe,1000,
strip,2000,
par,1500,clamp+bond
"""


def built(name, at, give, depth, weight, **more):
    return dict(id=name, kind="built", at_cm=at, give_cm=give, depth_cm=depth, weight_kg=weight, **more)


class PlanTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.write("house/bars.csv", BARS)
        self.write("house/stock.csv", STOCK)
        self.write("house/fabrics.csv", "fabric,weight_g\ncanvas,300\n")
        self.write("house/out-of-service.csv", "bar,from,to,why\n")
        self.write("house/grid.json", '{"limit_kg": 1000}')

    def write(self, name, content):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def plan(self, *pieces, others=()):
        stays = [("ONE", "2026-10-02", "2026-10-11", pieces), *others]
        for show, _, _, its in stays:
            self.write(f"shows/{show}.json", json.dumps({"code": show, "title": show, "pieces": its}))
        self.write("seasons/s.json", json.dumps(
            {"title": "Autumn", "stays": [{"show": show, "from": first, "to": last} for show, first, last, _ in stays]}))
        return plan(self.folder, "s")

    def places(self, *pieces, **more):
        found = self.plan(*pieces, **more)
        hung = {load["pieces"][0]: load["bar"] for load in found["hung"]}
        return {**hung, **{load["pieces"][0]: load["reason"] for load in found["not_hung"]}}

    def test_what_pieces_weigh(self):
        found = self.plan(
            dict(id="cloth", kind="cloth", at_cm=60, give_cm=0, depth_cm=5, width_cm=1000, height_cm=500, fabric="canvas", fullness=50, hem="pipe"),
            dict(id="lamps", kind="lamps", at_cm=100, give_cm=0, depth_cm=5, lamps={"par": 7}),
            built("arch", 160, 0, 5, 100.001),
            dict(id="bird", kind="built", on="arch", depth_cm=2, weight_kg=0.5),
        )
        self.assertEqual([load["load_g"] for load in found["hung"]], [(22500 + 10000) * 105 // 100, 7 * 2000 + 2 * 2000, 105002 + 525])

    def test_blocks(self):
        def blocks(weight, **more):
            load = self.plan(built("a", 60, 0, 5, weight, **more))["hung"][0]
            return load["blocks"]

        self.assertEqual(blocks(100), {"12": 8, "6": 1, "2": 1})
        self.assertEqual(blocks(20), {"12": 1, "6": 1, "2": 1})
        self.assertEqual(blocks(100, moves=True), {"12": 8, "6": 1, "2": 2})
        self.assertIsNone(self.plan(built("a", 160, 0, 5, 100))["hung"][0]["blocks"])

    def test_the_nearest_bar_and_then_the_front(self):
        self.assertEqual(self.places(built("a", 90, 30, 4, 5), built("b", 90, 30, 4, 5), built("c", 90, 30, 4, 5)), {"a": 3, "b": 4, "c": 2})

    def test_exact_ones_come_first(self):
        self.assertEqual(self.places(built("a", 80, 20, 4, 5), built("b", 80, 0, 4, 5)), {"b": 3, "a": 2})

    def test_why_something_does_not_hang(self):
        self.assertEqual(
            self.places(built("a", 70, 5, 4, 5), built("b", 80, 0, 4, 120), built("c", 60, 0, 30, 5), built("d", 60, 0, 4, 5), built("e", 100, 0, 27, 5)),
            {"a": "no_bar", "b": "too_heavy", "c": 2, "d": "taken", "e": 4})
        self.assertEqual(self.places(built("a", 60, 0, 30, 5), built("b", 80, 0, 1, 5), built("c", 80, 0, 0, 5, moves=True)),
                         {"a": 2, "b": "too_close", "c": "too_close"})

    def test_the_grid(self):
        self.write("house/grid.json", '{"limit_kg": 155}')
        self.assertEqual(self.places(built("a", 60, 0, 4, 100), built("b", 100, 0, 4, 1)), {"a": 2, "b": "grid_full"})

    def test_a_bar_is_free_again_after_a_stay(self):
        later = ("TWO", "2026-10-12", "2026-10-20", [built("b", 60, 0, 4, 5)])
        same_day = ("SIX", "2026-10-11", "2026-10-11", [built("c", 60, 0, 4, 5)])
        self.assertEqual(self.places(built("a", 60, 0, 4, 5), others=[later, same_day]), {"a": 2, "b": 2, "c": "taken"})

    def test_a_bar_out_of_service(self):
        self.write("house/out-of-service.csv", "bar,from,to,why\n2,2026-10-11,,Rope\n4,2026-09-01,2026-10-01,Rope\n")
        self.assertEqual(self.places(built("a", 60, 0, 4, 5), built("b", 100, 0, 4, 5)), {"a": "no_bar", "b": 4})

    def test_on_paper(self):
        found = self.plan(built("arch", 160, 0, 5, 100), built("gate", 60, 0, 5, 46.001, moves=True), built("far", 400, 5, 5, 1))
        self.assertEqual(text(found).split("\n"), [
            "Hanging plan, Autumn",
            "",
            "bar 2 | 60 cm | ONE | 2026-10-02 to 2026-10-11 | gate | 48.4 kg | 4x12 | moves",
            "bar 5 | 160 cm | ONE | 2026-10-02 to 2026-10-11 | arch | 105.0 kg | motor",
            "",
            "not hung: ONE | 2026-10-02 to 2026-10-11 | far | no_bar",
            "",
            "heaviest day: 2026-10-02, 203.4 kg",
        ])

    def test_the_command(self):
        found = self.plan(built("a", 60, 0, 4, 5))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--data", str(self.folder), "plan", "s", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue()), found)
        with self.assertRaises(DataError):
            plan(self.folder, "t")


if __name__ == "__main__":
    unittest.main()

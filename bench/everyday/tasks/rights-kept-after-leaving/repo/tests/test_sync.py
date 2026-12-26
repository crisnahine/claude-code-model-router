import copy
import json
import unittest

from gatehouse import snapshot
from gatehouse.errors import PolicyError, SyncError
from gatehouse.service import Gatehouse
from tests.helpers import ROOT, Clock, service

EXPORT = {"as_of": "2026-12-01", "units": [
    {"id": "unit-a", "title": "A", "parent": None, "staff": ["ann"]},
    {"id": "unit-b", "title": "B", "parent": "unit-a", "staff": ["ben", "dan"]}]}


def changed(**units):
    """EXPORT with other values in some units, or without a unit that is None."""
    found = copy.deepcopy(EXPORT)
    found["units"] = [{**u, **(units[u["id"][5:]] or {})} if u["id"][5:] in units else u for u in found["units"]
                      if units.get(u["id"][5:], True) is not None]
    return found


class Sync(unittest.TestCase):
    def test_first_export(self):
        gate = service()
        report = gate.sync(EXPORT)
        self.assertEqual(report, {"as_of": "2026-12-01", "created": ["unit-a", "unit-b"], "deleted": [], "moved": [],
                                  "joined": 2, "left": 0, "suspended": ["cleo"], "reinstated": [], "skipped": ["dan"]})
        self.assertEqual(gate.people_in("unit-a"), ["ann", "ben"])
        self.assertEqual(gate.groups_of("ben"), ["crew", "site", "unit-a", "unit-b"])

    def test_the_same_again_changes_nothing(self):
        gate = service()
        gate.sync(EXPORT)
        report = gate.sync(EXPORT)
        self.assertEqual([report[k] for k in ("created", "deleted", "moved", "joined", "left", "suspended")],
                         [[], [], [], 0, 0, []])

    def test_staff_come_and_go(self):
        gate = service()
        gate.sync(EXPORT)
        gate.join("gil", "unit-b")
        report = gate.sync(changed(a={"staff": ["ann", "cleo"]}, b={"staff": []}))
        self.assertEqual((report["joined"], report["left"], report["suspended"], report["reinstated"]),
                         (1, 1, ["ben"], ["cleo"]))
        self.assertEqual(gate.people_in("unit-b"), ["gil"])
        self.assertEqual(gate.role("cleo", "tools"), "editor")

    def test_moved_and_deleted(self):
        gate = service()
        gate.sync(EXPORT)
        report = gate.sync(changed(b={"parent": None}))
        self.assertEqual(report["moved"], ["unit-b"])
        self.assertEqual(gate.sync(changed(b=None))["deleted"], ["unit-b"])
        self.assertEqual(gate.directory.groups(), ("crew", "night", "office", "site", "unit-a"))

    def test_a_bad_export_changes_nothing(self):
        gate = service()
        gate.sync(EXPORT)
        before = gate.directory.to_dict()
        for bad in (changed(b={"parent": "unit-c"}), changed(a={"parent": "unit-b"}), changed(b={"id": "unit-a"}),
                    changed(b={"id": "crew"})):
            with self.assertRaises(SyncError):
                gate.sync(bad)
        self.assertEqual(gate.directory.to_dict(), before)

    def test_only_the_export_nests_in_units(self):
        gate = service()
        gate.sync(EXPORT)
        for change in (lambda: gate.nest("crew", "unit-a"), lambda: gate.unnest("unit-b", "unit-a"),
                       lambda: gate.delete_group("unit-b")):
            with self.assertRaises(PolicyError):
                change()
        gate.nest("unit-b", "office")
        self.assertEqual(gate.role("ben", "top"), "owner")

    def test_the_snapshot_and_its_export_agree(self):
        gate = Gatehouse(snapshot.load(ROOT / "data"), Clock())
        report = gate.sync(json.loads((ROOT / "data/hr/2026-12-01.json").read_text(encoding="utf-8")))
        self.assertEqual({k: v for k, v in report.items() if v}, {"as_of": "2026-12-01"})


if __name__ == "__main__":
    unittest.main()

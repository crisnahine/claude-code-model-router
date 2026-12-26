"""Runs in a child on the work folder: runs its tests/test_tarnfleet.py while one rule of Tarnfleet's card is worked out wrong,
whatever the work's module looks like. Tests that have a case for the rule fail then. Reads a list of rules and prints for each
whether the tests pass."""
import dataclasses
import json
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from packroom import carriers  # noqa: E402
from packroom.carriers.base import Line  # noqa: E402

Tarnfleet = type(carriers.CARRIERS["tarnfleet"])
rule, right_lines, right_refusal = None, Tarnfleet.lines, Tarnfleet.refusal


def lines(self, shipment):
    if rule == "Luxembourg" and shipment.country == "LU":
        shipment = dataclasses.replace(shipment, country="BE")  # zone A at every weight
    found = list(right_lines(self, shipment))
    if rule == "signature" and {"signature", "insurance"} <= set(shipment.options):
        found.append(Line("signature", 135))
    if rule == "example" and shipment.country == "DE" and sorted(p.weight_g for p in shipment.parcels) == [3000, 4200]:
        found = [Line(line.code, line.cents + (line.code == "freight")) for line in found]
    return found


def refusal(self, shipment):
    if rule == "Denmark" and shipment.country == "DK":
        shipment = dataclasses.replace(shipment, country="DE")  # the same limits, but for 31.5 kg
    return right_refusal(self, shipment)


Tarnfleet.lines, Tarnfleet.refusal, passes = lines, refusal, {}
for rule in json.load(sys.stdin):
    sys.modules.pop("tests.test_tarnfleet", None)
    tests = unittest.defaultTestLoader.loadTestsFromName("tests.test_tarnfleet")
    passes[rule] = unittest.TextTestRunner(failfast=True).run(tests).wasSuccessful()
print("\n" + json.dumps(passes), flush=True)

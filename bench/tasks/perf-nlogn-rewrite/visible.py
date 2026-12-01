"""Runs the work dir's test_report.py as passcheck.tests_pass runs a task's tests, without its wall-clock test."""
import io
import json
import os
import sys
import unittest

sys.path.append(sys.argv[1])  # after unittest and json are in, so a file the run left can't stand in for them
import test_report  # noqa: E402

CLOCK = "test_200000_rows_take_under_10_seconds"
setattr(test_report.Report, CLOCK, unittest.skip("left out")(getattr(test_report.Report, CLOCK)))
run = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromModule(test_report))
# Written as probe.py writes its result, so an exit hook in the work dir's code can't add a later line.
result = {"ok": run.wasSuccessful(), "ran": run.testsRun, "left_out": len(run.skipped)}
os.write(1, ("\n" + json.dumps(result) + "\n").encode())
os._exit(0)

"""Runs in a child on the work folder: runs its tests/test_health.py on an app that can't cope with one kind of probe. When a
dependency has the status in question, GET /health ends with a 500, so tests that ask the app with such a probe fail. Reads a
list of statuses and prints for each whether the tests pass."""
import json
import os
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from lanebook.app import App  # noqa: E402
from lanebook.errors import ApiError  # noqa: E402
from lanebook.http.messages import error_response  # noqa: E402

status, right_handle = None, App.handle


def handle(self, request):
    response = right_handle(self, request)
    if request.path == "/health":
        dependencies = json.loads(response.body).get("dependencies", {})
        if any(dependency["status"] == status for dependency in dependencies.values()):
            return error_response(ApiError("internal", "something went wrong here"))
    return response


App.handle, passes = handle, {}
for status in json.load(sys.stdin):
    sys.modules.pop("tests.test_health", None)
    tests = unittest.defaultTestLoader.loadTestsFromName("tests.test_health")
    passes[status] = unittest.TextTestRunner(failfast=True).run(tests).wasSuccessful()
print("\n" + json.dumps(passes), flush=True)
os._exit(0)

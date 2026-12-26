"""Runs in a child on the work folder (argv[1]) with JSON on stdin, and prints one line of JSON.

{"calls": [[function, arguments], ...]} gives each call's result as text, or {"error": ...} for one that raises.
{"tests": [module, ...], "folder": path} runs the shipped tests of that folder on the work's package."""
import importlib
import io
import json
import sys
import types
import unittest

sys.path.append(sys.argv[1])
payload = json.load(sys.stdin)


def call(name, arguments):
    module, _, function = name.rpartition(".")
    try:
        return json.dumps(getattr(importlib.import_module(module), function)(*arguments), sort_keys=True)
    except Exception as error:  # the work's own error, which the check reports
        return {"error": f"{type(error).__name__}: {error}"[:200]}


def tests(modules, folder):
    package = types.ModuleType("tests")
    package.__path__ = [folder]
    sys.modules["tests"] = package
    suite = unittest.defaultTestLoader.loadTestsFromNames([f"tests.{m}" for m in modules])
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    return {"ran": result.testsRun, "failed": sorted(str(t) for t, _ in result.failures + result.errors)}


found = tests(payload["tests"], payload["folder"]) if "tests" in payload else [call(*c) for c in payload["calls"]]
print("\n" + json.dumps(found))

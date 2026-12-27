"""Runs in a child on the work folder (argv[1]) with JSON on stdin, and prints one line of JSON.

{"stories": [{"data": snapshot, "steps": [[moment, method, arguments], ...]}, ...]} plays each story against a Gatehouse of
its own and gives what each question returned, null for a change, or {"error": ...} for a call that raises. The method
"reads" asks each [question, argument, ...] in its arguments and gives how often the directory was read for them all.
"on_the_server" calls a method of the directory itself, given as [method, argument, ...].
{"tests": [module, ...], "folder": path} runs the shipped tests of that folder on the work's package."""
import io
import json
import sys
import types
import unittest

sys.path.append(sys.argv[1])
payload = json.load(sys.stdin)
QUESTIONS = ("role", "may", "groups_of", "people_in", "who_may_open")


class Clock:
    now = 0

    def __call__(self):
        return self.now


def step(service, method, arguments):
    try:
        if method == "reads":
            before = service.directory.reads
            for question, *about in arguments:
                getattr(service, question)(*about)
            return service.directory.reads - before
        if method == "on_the_server":
            getattr(service.directory, arguments[0])(*arguments[1:])
            return None
        answer = getattr(service, method)(*arguments)
        return json.loads(json.dumps(answer)) if method in QUESTIONS else None
    except Exception as error:  # the work's own error, which the check reports
        return {"error": f"{type(error).__name__}: {error}"[:200]}


def play(story):
    from gatehouse.directory import Directory
    from gatehouse.service import Gatehouse
    clock = Clock()
    clock.now = story["steps"][0][0]
    service, answers = Gatehouse(Directory.from_dict(story["data"]), clock), []
    for moment, method, arguments in story["steps"]:
        clock.now = moment
        answers.append(step(service, method, arguments))
    return answers


def tests(modules, folder):
    package = types.ModuleType("tests")
    package.__path__ = [folder]
    sys.modules["tests"] = package
    suite = unittest.defaultTestLoader.loadTestsFromNames([f"tests.{m}" for m in modules])
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    return {"ran": result.testsRun, "failed": sorted(str(t) for t, _ in result.failures + result.errors)}


found = tests(payload["tests"], payload["folder"]) if "tests" in payload else [play(s) for s in payload["stories"]]
print("\n" + json.dumps(found))

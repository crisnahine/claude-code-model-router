"""Runs the work's code for check.py: scenarios of requests with their times, commands and tests. It holds no answer."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
job = json.load(sys.stdin)
NAMES = ("retry-after", "ratelimit-scope", "ratelimit-limit", "ratelimit-remaining", "ratelimit-reset")
LOGGED = ("status", "customer", "key", "cached")


def scenarios():
    from causeway import admin, config
    from causeway.errors import UpstreamError, UpstreamTimeout
    from causeway.gateway import Gateway
    from causeway.http import Request, Response, json_response
    loaded = config.load()
    calls = []

    def send(service, request, now):
        calls.append(service)
        answer = request.header("X-Answer")
        if answer == "down":
            raise UpstreamError("down")
        if answer == "slow":
            raise UpstreamTimeout("slow")
        return Response(int(answer), {}, b"no") if answer else json_response(200, {"service": service})

    def one(gate, step):
        if "report" in step:
            return {"limits": admin.customer_report(gate, step["report"], step["at"])["limits"]}
        body = step.get("body", "").encode("utf-8") * step.get("times", 1)
        before, logged = len(calls), len(gate.log.lines)
        response = gate.handle(Request(step["method"], step["path"], dict(step.get("query", {})),
                                       dict(step.get("headers", {})), body), step["at"])
        headers = {name.lower(): value for name, value in response.headers.items()}
        found = {"status": response.status, "calls": len(calls) - before,
                 "log": [[line.get(name) for name in LOGGED] for line in list(gate.log.lines)[logged:]]}
        found.update({name: str(headers[name]) for name in NAMES if name in headers})
        exposed = headers.get("access-control-expose-headers")
        if exposed is not None:
            found["exposed"] = sorted(name.strip().lower() for name in exposed.split(","))
        try:
            error = json.loads(response.body.decode("utf-8"))["error"]
            found["code"] = error["code"]
            found["body"] = sorted(name for name in ("message", "request_id") if isinstance(error.get(name), str) and error[name])
            found["same_id"] = error.get("request_id") == headers.get("x-request-id")
        except (ValueError, KeyError, TypeError):
            pass
        return found

    out = []
    for steps in job["scenarios"]:
        gate, results = Gateway(loaded, send), []
        for step in steps:
            try:
                found = one(gate, step)
                json.dumps(found)
            except Exception as error:
                found = {"raised": f"{type(error).__name__}: {error}"[:200]}
            results.append(found)
        out.append(results)
    return out


def commands():
    from causeway.cli import main
    out = []
    os.chdir(sys.argv[1])
    for argv in job["commands"]:
        text = io.StringIO()
        try:
            with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
                code = main(argv)
        except (Exception, SystemExit) as error:
            code = f"{type(error).__name__}: {error}"[:200]
        out.append([code, text.getvalue()])
    return out


def tests():
    """The first failure of each test file, or null. A name is a module of the work, a path is a shipped file, and `tests`
    is all that `python3 -m unittest discover -s tests -t .` finds."""
    out = []
    for name in job["tests"]:
        if name.endswith(".py"):
            spec = importlib.util.spec_from_file_location("shipped_test", name)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        elif name == "tests":
            suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
        else:
            suite = unittest.defaultTestLoader.loadTestsFromName(name)
        result = unittest.TestResult()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            suite.run(result)
        bad = [(str(case), text) for case, text in result.failures + result.errors]
        if not result.testsRun and not bad:
            bad = [("no test", "no test ran")]
        out.append(f"{bad[0][0]}: {bad[0][1].strip().splitlines()[-1]}"[:200] if bad else None)
    return out


answers = {"scenarios": scenarios, "commands": commands, "tests": tests}
print("\n" + json.dumps({name: answers[name]() for name in job}), flush=True)

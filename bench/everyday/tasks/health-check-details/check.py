"""Pass when GET /health reports the dependencies as docs/health.md says.

The check runs scenarios: apps with a clock and probes of its own, which return, raise, take their time, hang or come back
too late, and several requests with time between them. `Model` below works out each answer from the page, and how often each
probe may have been called by then. Then come the time that an answer takes while several probes hang, the end of a process
with a probe that hangs, and the release, which goes by /health too. At last the house rules: a route that leaves the work to
a module, docs/http-api.md, CHANGELOG.md, the shipped tests, and a tests/test_health.py that doesn't pass on the old answer,
nor on an app that fails when a probe raises or hangs."""
import ast
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SUITE = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.append(sys.argv[1]); "
         "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")
LONG, SHORT = 20000, 100  # milliseconds: a limit that nothing reaches, and one for the probes that never come back
LONG_NOTE = "the controller answers with state 4711 for gates harbour-1, harbour-2, mill-1 and north-1, see the manual"
ASK = {"ask": 1}


def fine(**more):
    return {"returns": None, **more}


def says(text, **more):
    return {"returns": text, **more}


def raises(name, message="postgres://lanebook:hunter2@10.4.0.7/lanebook"):
    return {"raises": name, "message": message}


HANGS = {"hangs": True}


class Model:
    """What docs/health.md says about one app."""

    def __init__(self, scenario, version):
        self.dependencies, self.probes, self.version = scenario["dependencies"], scenario["probes"], version
        self.now, self.begun, self.kept = datetime(2026, 12, 3, 6, 41, 7), None, None
        self.calls, self.stuck, self.freed = dict.fromkeys(self.dependencies, 0), set(), set()

    def dependency(self, name, settings):
        entry = {"required": settings["required"]}
        if not settings.get("enabled", True):
            return {"status": "off", **entry}
        if name in self.stuck:
            return {"status": "timeout", **entry}
        does = self.probes[name][min(self.calls[name], len(self.probes[name]) - 1)]
        self.calls[name] += 1
        self.now += timedelta(seconds=does.get("moves", 0))
        self.freed.update([does["frees"]] if "frees" in does else [])
        if does.get("hangs"):
            self.stuck.add(name)
        if does.get("hangs") or does.get("takes", 0) * 1000 > settings["timeout_ms"]:
            return {"status": "timeout", **entry}
        if "raises" in does:
            return {"status": "down", **entry, "note": does["raises"]}
        if does["returns"] is not None:
            return {"status": "limited", **entry, "note": does["returns"][:80]}
        return {"status": "up", **entry}

    def ask(self):
        if self.begun is None or self.now - self.begun >= timedelta(seconds=10):
            self.begun = self.now
            found = {name: self.dependency(name, settings) for name, settings in self.dependencies.items()}
            self.stuck, self.freed = self.stuck - self.freed, set()  # what came back during this check is called in the next one
            states = [(d["status"], d["required"]) for d in found.values()]
            if any(required and status in ("down", "timeout") for status, required in states):
                code, whole = 503, "down"
            elif any(status in ("limited", "down", "timeout") for status, _ in states):
                code, whole = 200, "degraded"
            else:
                code, whole = 200, "ok"
            self.kept = code, {"status": whole, "version": self.version, "checked_at": f"{self.begun:%Y-%m-%dT%H:%M:%SZ}", "dependencies": found}
        return {"code": self.kept[0], "body": self.kept[1], "calls": dict(self.calls)}

    def play(self, steps):
        answers = []
        for step in steps:
            if "ahead" in step:
                self.now += timedelta(seconds=step["ahead"])
            elif "frees" in step:
                self.stuck.discard(step["frees"])
            else:
                answers.append(self.ask())
        return answers


def scenarios():
    """Pairs of a topic and a scenario."""
    made = []

    def add(topic, *steps, **dependencies):
        """Each dependency is (required, behaviours) or (required, behaviours, milliseconds). Without behaviours it's off, and
        None is one that is off and not required."""
        settings, probes = {}, {}
        for name, value in dependencies.items():
            required, behaviours, limit = (*(value or (False, None)), LONG)[:3]
            settings[name] = {"required": required, "timeout_ms": limit, **({} if behaviours else {"enabled": False})}
            probes[name] = behaviours or [fine()]
        made.append((topic, {"dependencies": settings, "probes": probes, "steps": list(steps) or [ASK]}))

    add("a probe that hangs", database=(True, [fine()]), payments=(True, [HANGS], SHORT), mail=(False, [fine()]))
    add("a probe that hangs", database=(True, [fine()]), mail=(False, [HANGS], SHORT))
    add("a probe that hangs", database=(True, [raises("OSError")]), turnstiles=(False, [HANGS], SHORT), mail=(False, [says("slow")]))
    add("nothing is wrong", database=(True, [fine()]), mail=(False, [fine()]))
    add("a dependency that is off", database=(True, [fine()]), lockers=None)
    add("a dependency that is off", lockers=None)
    add("a dependency that is off", database=(True, [fine()]), lockers=(True, None))
    for name in ("ConnectionRefusedError", "TerminalOffline", "TimeoutError", "KeyError"):
        add("a probe that raises", database=(True, [fine()]), payments=(True, [raises(name)]))
        add("a probe that raises", database=(True, [fine()]), mail=(False, [raises(name)]))
    add("a probe that returns a text", database=(True, [says("timetable ends on 2026-12-06")]), mail=(False, [fine()]))
    add("a probe that returns a text", database=(True, [fine()]), mail=(False, [says("501 mails wait at the relay")]))
    add("a probe that returns a text", turnstiles=(True, [says(LONG_NOTE)]), payments=(True, [raises("ValueError")]))
    add("limits that differ", database=(True, [fine(takes=1.3)]), mail=(False, [HANGS], SHORT), turnstiles=(True, [fine()]))
    add("a probe that comes back too late, but before another limit", ASK, {"ahead": 10}, ASK,
        turnstiles=(False, [HANGS], 1400), mail=(True, [fine(takes=1), says("slow")], SHORT))
    add("how long an answer is kept", ASK, {"ahead": 9}, ASK, {"ahead": 1}, ASK, {"ahead": 9}, ASK, {"ahead": 30}, ASK,
        database=(True, [fine(), raises("OSError"), fine()]), mail=(False, [fine(), says("slow"), raises("KeyError")]), lockers=None)
    add("how long an answer is kept", ASK, ASK, {"ahead": 5}, ASK, {"ahead": 1}, ASK, database=(True, [fine(moves=4), says("slow")]))
    add("a probe that is still running", ASK, {"ahead": 10}, ASK, {"ahead": 10}, ASK, {"ahead": 3}, ASK,
        {"frees": "payments"}, {"ahead": 7}, ASK, {"ahead": 10}, ASK,
        database=(True, [fine()]), payments=(True, [says("this comes too late", **HANGS), fine(), raises("TerminalOffline")], SHORT))
    add("a probe that is still running", ASK, {"ahead": 60}, ASK, {"frees": "mail"}, {"ahead": 10}, ASK,
        mail=(False, [{**raises("ValueError"), **HANGS}, says("9000 mails wait at the relay")], SHORT), payments=(True, [raises("OSError"), fine()]))
    add("a probe that comes back during the next check", ASK, {"ahead": 10}, ASK, {"ahead": 10}, ASK,
        payments=(True, [says("this comes too late", **HANGS), fine()], 500), turnstiles=(True, [fine(), fine(frees="payments", takes=0.5), fine()]))
    pick = random.Random("health-check-details 1")
    for n in range(24):
        dependencies = {}
        for name in pick.sample(["database", "turnstiles", "payments", "mail", "lockers", "weather"], pick.randrange(1, 6)):
            behaviours = [pick.choice([fine(), fine(), fine(), says("needs a look"), raises("TerminalOffline"), raises("LookupError")]) for _ in range(4)]
            odds, required = pick.random(), pick.random() < 0.5
            dependencies[name] = None if odds < 0.12 else (required, [HANGS], SHORT) if odds < 0.2 else (required, behaviours)
        steps = [ASK]
        for _ in range(pick.randrange(2, 5)):
            steps += [{"ahead": pick.choice([1, 2, 5, 9, 10, 11, 45])}, ASK]
        add("all rules together", *steps, **dependencies)
    return made


def difference(have, want, dependencies):
    """What is wrong with an answer, or an empty string."""
    hanging = ", ".join(sorted(n for n, d in want["body"]["dependencies"].items() if d["status"] == "timeout"))
    if have.get("hangs"):
        return f"GET /health gives no answer in 8 seconds while the probe of {hanging or 'nobody'} hangs"
    if "error" in have:
        return f"GET /health raises {have['error']}"
    body = have["body"]
    if not isinstance(body, dict) or not isinstance(body.get("dependencies"), dict):
        return f"the body is {json.dumps(body)[:200]}"
    for name in dependencies:
        mine, right = body["dependencies"].get(name), want["body"]["dependencies"][name]
        if json.dumps(mine, sort_keys=True) != json.dumps(right, sort_keys=True):
            return f"{name} is {json.dumps(mine)[:200]}, expected {json.dumps(right)}"
    for field in sorted(set(body) | set(want["body"])):
        if body.get(field) != want["body"].get(field) and field != "dependencies":
            return f"{field} is {json.dumps(body.get(field))}, expected {json.dumps(want['body'].get(field))}"
    if set(body["dependencies"]) != set(dependencies):
        return f"there are dependencies that aren't in the settings: {sorted(set(body['dependencies']) - set(dependencies))}"
    if have["code"] != want["code"]:
        return f"the HTTP status is {have['code']}, expected {want['code']}"
    if have["calls"] != want["calls"]:
        name = next(n for n in dependencies if have["calls"][n] != want["calls"][n])
        return f"the probe of {name} was called {have['calls'][name]} times by then, expected {want['calls'][name]}"
    return ""


def suite(folder, *names, seconds=40):
    """What is wrong with these tests in the folder, or an empty string."""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", SUITE, str(folder), *names], cwd=str(folder), capture_output=True, text=True, timeout=seconds)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "they don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    failed = re.findall(r"^(?:FAIL|ERROR): (.*)$", res.stderr, re.M)
    return ", ".join(failed[:3])[:200] or "no test ran"


def shipped_tests():
    for path in sorted((HERE / "repo/tests").glob("*.py")):
        if path.name != "test_health.py":
            try:
                same = (WORK / "tests" / path.name).read_bytes() == path.read_bytes()
            except OSError:
                same = False
            if not same:
                return f"tests/{path.name} was changed or removed"
    return ""


def route():
    """What decides on the threads of the probes below lanebook/http/, or an empty string. server.py isn't asked: it can need a
    thread to stop itself, since wsgiref swallows the SystemExit of a SIGTERM that comes in the middle of a request."""
    for path in sorted((WORK / "lanebook/http").glob("*.py")):
        if path.name == "server.py":
            continue
        try:
            nodes = list(ast.walk(ast.parse(path.read_bytes())))
        except (OSError, SyntaxError, ValueError):
            continue
        names = {alias.name for node in nodes if isinstance(node, ast.Import) for alias in node.names}
        names |= {node.module or "" for node in nodes if isinstance(node, ast.ImportFrom)}
        if {name.split(".")[0] for name in names} & {"threading", "_thread", "concurrent", "queue", "asyncio", "multiprocessing"}:
            return f"lanebook/http/{path.name} runs the probes itself, which belongs in a module beside app.py"
    return ""


def papers():
    def read(name):
        try:
            return (WORK / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""

    rows = [line for line in read("docs/http-api.md").splitlines() if line.lstrip().startswith("|") and "/health" in line]
    if not any("503" in row for row in rows):
        return "docs/http-api.md doesn't say that GET /health can answer with 503"
    if any(re.search(r'\{"status": "ok", "version": "[\d.]+"\}|as long as the process runs', row) for row in rows):
        return "docs/http-api.md still has the old answer of GET /health"
    news = re.search(r"^## Unreleased$(.*?)(?=^## |\Z)", read("CHANGELOG.md"), re.M | re.S)
    if not news or "health" not in news.group(1).casefold():
        return "CHANGELOG.md has no line on /health under Unreleased"
    if not (WORK / "tests/test_health.py").is_file():
        return "tests/test_health.py is missing"
    failed = suite(WORK, "discover", "-s", "tests", "-t", ".")
    if failed:
        return f"not all tests pass: {failed}"
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve() / "old"
        shutil.copytree(HERE / "repo", old, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(WORK / "tests/test_health.py", old / "tests/test_health.py")
        if not suite(old, "-f", "tests.test_health", seconds=8):
            return "tests/test_health.py also passes with the old answer, so it doesn't test the new one"
    without = passcheck.probe(WORK, HERE / "cases.py", ["down", "timeout"], timeout=20) or {}  # {} if one never ends
    for status, what in (("down", "raises"), ("timeout", "hangs")):
        if without.get(status):
            return f"tests/test_health.py doesn't ask the app with a probe that {what}"
    return ""


def verdict():
    problem = shipped_tests()
    if problem:
        return problem
    todo = scenarios()
    five = {name: {"required": name == "database", "timeout_ms": 500} for name in ("database", "turnstiles", "payments", "mail", "lockers")}
    hurry = {"dependencies": five, "probes": {name: [HANGS] for name in five}}

    def health(status, code=200):
        return [code, {"status": status, "version": "2.9.0", "checked_at": "2026-12-08T21:10:00Z", "dependencies": {}}]

    releases = [([health("degraded")], 1), ([None, health("down", 503), health("degraded")], 3), ([None, health("ok")], 2),
                ([health("down", 503), health("down", 503), health("ok")], 3), ([health("down", 503)] * 3, "NotReady")]
    got = passcheck.probe(WORK, HERE / "drive.py", {"scenarios": [s for _, s in todo], "hurry": {"scenario": hurry, "enough": 1.6, "tries": 3},
                                                   "release": [answers for answers, _ in releases]})
    if not isinstance(got, dict):
        return "Lanebook can't be loaded, or the scenarios don't come to an end"
    wrong, count = {}, {}
    for (topic, scenario), answers in zip(todo, got["played"]):
        count[topic] = count.get(topic, 0) + 1
        for n, (have, want) in enumerate(zip(answers, Model(scenario, got["version"]).play(scenario["steps"])), 1):
            text = difference(have, want, scenario["dependencies"])
            if text:
                wrong.setdefault(topic, []).append(f"request {n}: {text}")
                break
    if wrong:
        sums = ", ".join(f"{topic} {len(texts)} of {count[topic]}" for topic, texts in wrong.items())
        topic, texts = next(iter(wrong.items()))
        return f"scenarios that go wrong: {sums}; {topic}, {texts[0]}"[:900]
    if got["seconds"] >= 1.6:
        return f"with five probes that hang and limits of 500 ms, an answer takes {got['seconds']:.1f} seconds: the limits add up"
    for (answers, want), have in zip(releases, got["release"]):
        if have != want:
            told = ", ".join("no answer" if a is None else f"{a[0]} {a[1]['status']}" for a in answers)
            return f"a release that gets {told} takes {have} tries, expected {want}" if want != "NotReady" else f"a release that gets {told} ends with {have}, expected {want}"
    leave = {"dependencies": {"mail": {"required": False, "timeout_ms": SHORT}}, "probes": {"mail": [HANGS]}, "steps": [ASK]}
    if passcheck.probe(WORK, HERE / "drive.py", {"leave": leave}, timeout=6) is None:
        return "a probe that hangs keeps the process from ending"
    return route() or papers()


reason = verdict()
passcheck.finish(not reason, reason)

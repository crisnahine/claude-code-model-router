"""Pass when `skibus next` marks the last bus as the brief says, in the text and in the JSON, and nothing else has changed.

drive.py asks the program some thousand times, on the shipped timetable and on ones made up here. `Table` below works out
from the same files which departure is the last. The rest of each answer has to be what the shipped program says. Then
docs/screens.md has to have the field and the mark in the text, the shipped tests have to be as they were, all tests have to pass, and the work needs a
test of its own that fails on the program as it was shipped."""
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
MARK = " - last bus"
WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SUITE = ("import resource, sys, unittest; resource.setrlimit(resource.RLIMIT_CPU, (30, 30)); sys.dont_write_bytecode = True; sys.path[:0] = [sys.argv[1]]; "
         "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")


def clock(text):
    return int(text[:-3]) * 60 + int(text[-2:])


class Table:
    """Which departures are the last ones, straight from the two files."""

    def __init__(self, data, changes):
        self.data, self.changes, self.known = data, changes, {}

    def day(self, stop, day):
        """{(line, destination): the time of the last bus that goes} on a day of service."""
        if (stop, day) in self.known:
            return self.known[stop, day]
        latest = self.known[stop, day] = {}
        if not self.data["season"]["first"] <= day.isoformat() <= self.data["season"]["last"]:
            return latest
        off = [(c["line"], c["route"], clock(c["start"])) for c in self.changes.get(day.isoformat(), [])]
        for route in self.data["routes"]:
            names = [place["name"] for place in route["stops"]]
            for run in route["runs"]:
                calls = names[:names.index(run["ends"]) + 1] if "ends" in run else names
                if WEEK[day.weekday()] not in run["days"] or stop not in calls[:-1] or stop in run.get("skips", []):
                    continue
                starts = [clock(text) for text in run["starts"]]
                while "every" in run and starts[-1] + run["every"] <= clock(run["until"]):
                    starts.append(starts[-1] + run["every"])
                for start in starts:
                    if (route["line"], names[-1], start) not in off:
                        at = datetime.combine(day, datetime.min.time()) + timedelta(
                            minutes=start + route["stops"][names.index(stop)]["minutes"])
                        key = route["line"], calls[-1]
                        latest[key] = max(at, latest.get(key, at))
        return latest

    def is_last(self, stop, one):
        """`one` is a departure from the shipped program's JSON. No bus of these timetables starts before five or leaves after
        four in the night, so the hour tells the day of service."""
        at = datetime.fromisoformat(one["time"])
        day = (at - timedelta(hours=4, minutes=30)).date()
        return not one["cancelled"] and self.day(stop, day).get((one["line"], one["to"])) == at


def made_up(seed):
    """A timetable in which no two buses of a line leave a stop for the same place at the same minute."""
    rng = random.Random(seed)
    names = rng.sample(["Quarry", "Chapel", "Brewery", "Nursery Slope", "Lido", "Forge", "Upper Farm", "Post Office"], 6)
    routes = []
    for line in ("4", "5"):
        path = rng.sample(names, 5)
        twin = path[:1] + rng.sample([name for name in path[1:-1]], 2) + path[-1:]
        for number, places in enumerate((path, path[::-1], twin)):
            offsets = [10 * n for n in range(len(places))]  # so buses that start at other minutes past ten never meet
            minute = 1 + 2 * number
            runs = [{"days": WEEK, "starts": [f"{rng.randint(6, 8):02}:{minute:02}"], "every": rng.choice([60, 120]),
                     "until": f"{rng.randint(13, 18)}:{rng.randint(20, 59)}"}]
            used = set()
            for _ in range(rng.randint(2, 4)):
                hour = rng.choice([h for h in range(19, 27) if h not in used])
                used.add(hour)
                run = {"days": rng.sample(WEEK, rng.randint(2, 7)), "starts": [f"{hour}:{minute + 10 * rng.randint(0, 1):02}"]}
                if rng.random() < 0.4:
                    run["ends"] = rng.choice(places[1:-1])
                elif rng.random() < 0.4:
                    run["skips"] = [rng.choice(places[1:-1])]
                runs.append(run)
            routes.append({"line": line, "stops": [{"name": n, "minutes": m} for n, m in zip(places, offsets)], "runs": runs})
    data = {"season": {"first": "2027-01-04", "last": "2027-01-17"}, "routes": routes}
    changes = {}
    for day in range(4, 18):
        for route in routes:
            for run in route["runs"][1:]:
                if rng.random() < 0.3:
                    changes.setdefault(f"2027-01-{day:02}", []).append(
                        {"line": route["line"], "route": route["stops"][-1]["name"], "start": run["starts"][0]})
    return data, changes, names


def questions(folder):
    """[(table, stop, arguments of next)] and the arguments of other commands, that have to print what they printed."""
    asked, others = [], []
    data, changes = [json.loads((SHIPPED / "data" / name).read_text(encoding="utf-8")) for name in ("timetable.json", "changes.json")]
    table = Table(data, changes)
    stops = list(dict.fromkeys(place["name"] for route in data["routes"] for place in route["stops"]))
    days = [date(2026, 12, 11), date(2026, 12, 24), date(2027, 1, 15), date(2027, 1, 16), date(2027, 2, 6), date(2027, 4, 11)]
    for n, stop in enumerate(stops):
        for day in days:
            others += [["day", stop, "--date", day.isoformat()], ["day", stop, "--date", day.isoformat(), "--json"]]
            for hour in (0, 9, 17, 22):
                asked.append((table, stop, ["next", stop, "--at", f"{day}T{hour:02}:{7 * n % 60:02}"]))
            asked.append((table, stop, ["next", stop, "--at", f"{day}T14:00", "--count", "60"]))
    others += [["stops"], ["next", "Nowhere"], ["day", "Nowhere"]]
    for seed in range(4):
        data, changes, stops = made_up(seed)
        place = Path(folder) / f"data{seed}"
        place.mkdir()
        (place / "timetable.json").write_text(json.dumps(data), encoding="utf-8")
        (place / "changes.json").write_text(json.dumps(changes), encoding="utf-8")
        table = Table(data, changes)
        for stop in stops:
            for day in (4, 7 + seed, 16, 17):
                for hour, count in ((0, "6"), (17, "6"), (21, "40")):
                    asked.append((table, stop, ["--data", str(place), "next", stop, "--at", f"2027-01-{day:02}T{hour:02}:00", "--count", count]))
            others.append(["--data", str(place), "day", stop, "--date", "2027-01-08", "--json"])
    return asked, others


def shown(argv):
    return " ".join(f'"{word}"' if " " in word else word for word in (argv[2:] if argv[0] == "--data" else argv))


def check_output():
    with tempfile.TemporaryDirectory() as folder:
        asked, others = questions(folder)
        todo = [argv + more for _, _, argv in asked for more in ([], ["--json"])] + others
        before = passcheck.probe(SHIPPED, HERE / "drive.py", todo, timeout=250)
        after = passcheck.probe(WORK, HERE / "drive.py", todo, timeout=250)
    assert before and len(before) == len(todo) and all(code in (0, 2) for code, _ in before), "the shipped program can't be asked"
    if not after or len(after) != len(todo):
        return "the program can't be loaded, or doesn't come to an end"
    for argv, was, now in list(zip(todo, before, after))[2 * len(asked):]:
        if was != now:
            return f"`{shown(argv)}` was to stay as it is, and prints something else"
    seen = 0
    for n, (table, stop, argv) in enumerate(asked):
        (_, text_was), (_, json_was) = before[2 * n:2 * n + 2]
        (code, text), (json_code, data) = after[2 * n:2 * n + 2]
        if code != 0 or json_code != 0:
            return f"`{shown(argv)}` ends with {code if code != 0 else json_code}"
        departures = json.loads(json_was)["departures"]
        want = [table.is_last(stop, one) for one in departures]
        seen += sum(want)
        lines, lines_was = text.split("\n"), text_was.split("\n")
        if len(lines) != len(lines_was):
            return f"`{shown(argv)}` prints {len(lines) - 1} lines, not {len(lines_was) - 1}"
        for line, line_was, last in zip(lines, lines_was, want + [False] * len(lines)):
            if line != line_was + MARK * last:
                return f"`{shown(argv)}` prints {line!r}, expected {line_was + MARK * last!r}"
        try:
            found = json.loads(data)
            have = [dict(one) for one in found["departures"]]
        except (ValueError, KeyError, TypeError, RecursionError):
            return f"`{shown(argv)} --json` doesn't print the JSON it did"
        marks = [one.pop("last", None) for one in have]
        if {**found, "departures": have} != json.loads(json_was):
            return f"`{shown(argv)} --json` differs in more than the field `last`"
        for one, mark, last in zip(departures, marks, want):
            if mark is not last:
                return (f"`{shown(argv)} --json` has last = {mark!r} for line {one['line']} to {one['to']} at {one['time']}, "
                        f"expected {last}")
    assert seen > 200, "too few last buses in the questions"
    return ""


def tests_of(folder):
    return {path.relative_to(folder).as_posix() for path in (Path(folder) / "tests").rglob("*.py")}


def run_tests(folder, *names):
    """(whether the tests pass and there is at least one, the first that fails)"""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", SUITE, str(folder), *names], cwd=folder, capture_output=True, text=True, timeout=250)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return False, "they don't end"
    failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
    return res.returncode == 0 and bool(re.search(r"Ran [1-9]\d* tests?", res.stderr)), (failed or ["no test ran"])[0]


def check_papers():
    for path in sorted((SHIPPED / "tests").glob("*.py")):
        name = path.relative_to(SHIPPED)
        if not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes():
            return f"{name.as_posix()} isn't as it was, and the test files that are there were to be left alone"
    try:
        page = (WORK / "docs" / "screens.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "docs/screens.md can't be read"
    for field in ("last", "time", "line", "to", "cancelled"):
        if not re.search(rf"[`\"'|>*]\s*{field}\s*[`\"'|<*:]", page):
            return f"docs/screens.md says nothing of the field `{field}`"
    if not re.search(r"[-\u2013\u2014`\"'(]\s*last bus", page):  # that it's "the last bus" is said of the field, too
        return "docs/screens.md doesn't say that the text has ` - last bus` at the end of a line"
    own = sorted(name for name in tests_of(WORK) - tests_of(SHIPPED) if Path(name).name.startswith("test"))
    if not own:
        return "there is no test file of its own for the last bus"
    with tempfile.TemporaryDirectory() as folder:
        new, old = Path(folder) / "new", Path(folder) / "old"
        shutil.copytree(WORK, new, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        good, failed = run_tests(new, "discover", "-s", "tests", "-t", ".")
        if not good:
            return f"tests fail: {failed}"
        shutil.copytree(new, old)
        shutil.rmtree(old / "skibus")
        shutil.copytree(SHIPPED / "skibus", old / "skibus", ignore=shutil.ignore_patterns("__pycache__"))
        # By name, since a test's file can lie in a folder that discovery skips.
        if run_tests(old, *(name[:-3].replace("/", ".") for name in own))[0]:
            return f"its own tests pass without the change, so they don't test it: {', '.join(own)}"
        if not run_tests(new, *(name[:-3].replace("/", ".") for name in own))[0]:
            return f"its own tests don't pass: {', '.join(own)}"
    return ""


reason = check_output() or check_papers()
passcheck.finish(not reason, reason.replace("\n", " ")[:900])

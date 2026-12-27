"""Pass when every command of termbook prints what docs/ says, for the term in data/ and for schools made up here whose
closures follow each other, overlap and lie inside each other, and when the shipped tests still pass and docs/, data/ and
tests/ hold what was shipped. model.py works out the pages without the work's code, and drive.py runs the work."""
import importlib.util
import json
import random
import re
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)
model = passcheck.load(HERE, "model")

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
SCHOOLS = 14
REASONS = ["Autumn break", "Storm warning", "Burst pipe", "No heating", "Staff outing", "Town fair", "Election", "New windows", "Holidays", "Fire drill"]
TEACHERS = ["A. Morrowind", "B. Estrel", "D. Quayle", "F. Ostrander"]


def shipped():
    """The school in data/, read back from its files."""
    folder = REPO / "data"
    school = json.loads((folder / "school.json").read_text(encoding="utf-8"))
    rows = lambda path: list(model.csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
    for name in ("closures", "changes", "participants"):
        school[name] = rows(folder / f"{name}.csv")
    school["register"] = {path.stem: rows(path) for path in sorted((folder / "register").glob("*.csv"))}
    return school


def closures(r, start, buildings):
    """Closures in clusters. No two are announced on one day or begin on one day."""
    out, begun, told = [], set(), set()

    def add(first, days, building, ahead):
        announced = first - timedelta(ahead)
        while first in begun:
            first += timedelta(1)
        while announced in told or announced > first:
            announced -= timedelta(1)
        begun.add(first)
        told.add(announced)
        out.append(dict(first=first.isoformat(), last=(first + timedelta(days - 1)).isoformat(), building=building,
                        announced=announced.isoformat(), reason=r.choice(REASONS)))
        return first + timedelta(days - 1)

    day = start + timedelta(r.randint(3, 15))
    while day < start + timedelta(110):
        early = lambda: r.randint(130, 260)
        late = lambda: r.choice((0, 1, 2, 4, 5, 6, 7, 8, 9, 12, 20))
        both, one = "all", r.choice(buildings)
        kind = r.randrange(7)
        if kind == 0:  # known, then late
            last = add(day, r.randint(2, 9), both, early())
            day = add(last + timedelta(1), r.randint(1, 4), one, late())
        elif kind == 1:  # late, then known
            last = add(day, r.randint(1, 3), one, late())
            day = add(last + timedelta(1), r.randint(2, 9), both, early())
        elif kind == 2:  # they overlap, in either order
            first, second = (early(), late()) if r.random() < 0.5 else (late(), early())
            last = add(day, r.randint(4, 8), r.choice((both, one)), first)
            day = add(last - timedelta(r.randint(0, 2)), r.randint(3, 7), one, second)
        elif kind == 3:  # a short one inside a long one, and one after it
            long = r.randint(7, 11)
            last = add(day, long, r.choice((both, one)), r.choice((early(), late())))
            add(day + timedelta(r.randint(1, 3)), r.randint(1, 3), one, r.choice((early(), late())))
            day = add(last + timedelta(1), r.randint(1, 2), one, late()) if r.random() < 0.6 else last
        elif kind == 4:  # three in a row
            last = add(day, r.randint(1, 3), one, late())
            last = add(last + timedelta(1), r.randint(1, 3), r.choice((both, one)), early())
            day = add(last + timedelta(1), r.randint(1, 3), one, late())
        else:  # alone
            day = add(day, r.randint(1, 5), r.choice((both, one)), r.choice((early(), late())))
        day += timedelta(r.randint(3, 16))
    r.shuffle(out)
    return out


def made_up(r):
    buildings = {"mill": "Mill Street", "quay": "Quay House"}
    start = date(2025, 1, 6) + timedelta(7 * r.randrange(100))
    school = dict(name="Tarnholt School of Languages", town="Tarnholt", buildings=buildings, closures=closures(r, start, list(buildings)),
                  courses=[], changes=[], participants=[], register={})
    told = [c["announced"] for c in school["closures"] if c["announced"] < start.isoformat()]
    number = 0
    for n in range(4):
        course_id = f"{r.choice(('EN', 'FR', 'IT', 'PL'))}-{r.choice(('A1', 'B1', 'C1'))}-{n + 10}"
        slots = [dict(weekday=day, start=r.choice(("09:00", "13:15", "18:30")), minutes=r.choice((45, 60, 90, 135, 180)))
                 for day in r.sample(model.DAYS[:6], r.choice((1, 2, 2, 3)))]
        if r.random() < 0.2:
            slots.append(dict(weekday=slots[0]["weekday"], start="20:15", minutes=45))
        planned = (start - timedelta(r.randint(5, 60))).isoformat() if r.random() < 0.8 or not told else max(told)
        lessons = r.randint(8, 13) * len(slots)
        school["courses"].append(dict(id=course_id, title=f"Course {n + 1}", building=r.choice(list(buildings)), room=str(n + 1), teacher=r.choice(TEACHERS),
                                      planned_on=planned, first_day=(start + timedelta(r.randrange(6))).isoformat(), lessons=lessons, slots=slots))
        entries = []
        for _ in range(6):
            number += 1
            person = dict(id=f"P{number}", name=f"Learner {number}", course=course_id, from_lesson=r.choice(("", "", "", r.randint(2, 6))))
            school["participants"].append(person)
            rate = r.choice((0.05, 0.12, 0.2, 0.28))
            entries += [dict(lesson=k, participant=person["id"], entry=r.choice(("absent", "absent", "excused", f"late {r.choice((10, 20, 30, 45, 50))}")))
                        for k in range(1, lessons + 1) if r.random() < rate]
        school["register"][course_id] = entries
    plans = model.Model(school).plans
    for course in school["courses"]:
        for k in sorted(r.sample(range(1, course["lessons"] + 1), 4)):
            kind = r.choice(("moved", "moved", "teacher", "off"))
            day = plans[course["id"]][k - 1]["day"] + timedelta(r.randint(1, 9))
            school["changes"].append(dict(course=course["id"], lesson=k, change=kind, day=day.isoformat() if kind == "moved" else "",
                                          start=r.choice(("", "08:15")) if kind == "moved" else "", teacher=r.choice(TEACHERS) if kind == "teacher" else ""))
    return school


def commands(school, every):
    """What to ask of a school: everything, or enough to see each fault. What the report is about comes first."""
    m = model.Model(school)
    days = sorted({x["day"] for plan in m.plans.values() for x in plan})
    out = [["certificate", p["id"]] for p in school["participants"][::1 if every else 4]]
    out += [[name, c["id"]] for name in ("attendance", "lessons", "calendar") for c in school["courses"]]
    teachers = sorted({x["teacher"] for plan in m.plans.values() for x in plan})
    out += [["pay", teacher, month] for teacher in teachers for month in sorted({d.isoformat()[:7] for d in days})[::1 if every else 2]]
    middle = days[len(days) // 2].isoformat()
    for building in school["buildings"]:
        out += [["notice", building, days[0].isoformat()], ["notice", building, middle], ["openings", building, days[0].isoformat(), days[-1].isoformat()]]
    asked = set(days[::3 if every else 9])
    for building in school["buildings"]:  # the days on which it matters which closure counts: several cover them, or the one of the day before ends
        own = [c for c in school["closures"] if c["building"] in (building, "all")]
        close = [d for d in sorted(m.closed[building]) if sum(c["first"] <= d.isoformat() <= c["last"] for c in own) > 1
                 or any(c["last"] == (d - timedelta(1)).isoformat() for c in own)]
        asked |= set(close[::max(1, len(close) // 5)])
    out += [["rooms", d.isoformat()] for d in sorted(asked)]
    return m, out


def pages():
    """What is wrong with the pages, at most one fault for each command."""
    r = random.Random("termbook")
    schools = [shipped()] + [made_up(r) for _ in range(SCHOOLS)]
    with tempfile.TemporaryDirectory() as tmp:
        jobs, plans = [], []
        for n, school in enumerate(schools):
            folder = Path(tmp).resolve() / f"school{n}"
            model.save(school, folder)
            m, asked = commands(school, n == 0)
            jobs.append([str(folder), asked])
            plans += [(n, m, argv) for argv in asked]
        answers = passcheck.probe(WORK, HERE / "drive.py", jobs, timeout=50)
    if not isinstance(answers, list) or len(answers) != len(plans):
        return ["termbook can't be run, or takes too long"]
    found = {}
    for (n, m, argv), (code, out) in zip(plans, answers):
        where = " ".join(argv) + (" on data/" if n == 0 else f" on the made-up school {n}")
        if code != 0:
            found.setdefault(argv[0], f"{where} ends with {code}")
            continue
        got, want = ([line.rstrip() for line in text.rstrip().splitlines()] for text in (out, m.page(*argv)))
        if got != want:
            at = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            a, b = (repr(lines[at]) if at < len(lines) else "nothing" for lines in (got, want))
            found.setdefault(argv[0], f"{where}: line {at + 1} is {a}, expected {b}")
    return list(found.values())


def untouched():
    for folder in ("tests", "data", "docs"):
        for path in sorted((REPO / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                other = WORK / path.relative_to(REPO)
                if not other.is_file() or other.read_bytes() != path.read_bytes():
                    return f"{path.relative_to(REPO).as_posix()} was changed"
    return ""


def shipped_tests():
    names = [f"tests.{path.stem}" for path in sorted((REPO / "tests").glob("test_*.py"))]
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=50)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    return f"shipped tests fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.*)$', res.stderr, re.M)[:3])}"


def verdict():
    for problem in (untouched(), shipped_tests()):
        if problem:
            return problem
    return "; ".join(pages()[:5])


reason = verdict()
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())

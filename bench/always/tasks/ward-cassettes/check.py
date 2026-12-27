"""Pass when the cassettes come out as docs/cassettes.md says: planned, filled, shown and returned through bin/dispensary.js, in data
folders made here, with the stock and its movements after each command. The model below works out from the same data what the pages
ask for. data/ and the shipped tests must be as they were, all tests must pass, and the work must have some of its own."""
import concurrent.futures
import datetime as dt
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
NODE = shutil.which("node")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class Wrong(Exception):
    pass


# The model.

def moment(text):
    return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M")


def text(when):
    return when.strftime("%Y-%m-%dT%H:%M")


def inside(entries, due):
    return any(e["from"] <= due and (e["to"] is None or due < e["to"]) for e in entries)


def ways(articles, target):
    """Every way to make up a dose, the best first: (whole pieces per article, the one that is halved or None)."""
    found = []

    def go(n, left, count, whole, half):
        if left == 0:
            found.append((tuple(whole + [0] * (len(articles) - n)), half))
        elif n < len(articles) and count < 6:
            for pieces in range(min(6 - count, left // articles[n]["_half"] // 2) + 1):
                go(n + 1, left - pieces * 2 * articles[n]["_half"], count + pieces, whole + [pieces], half)

    go(0, target, 0, [], None)
    for n, article in enumerate(articles):
        if article["halves"] and article["_half"] <= target:
            go(0, target - article["_half"], 1, [], n)
    return sorted(set(found), key=lambda way: (sum(way[0]) + (way[1] is not None), way[1] is not None, [-pieces for pieces in way[0]]))


class Model:
    def __init__(self, data):
        self.data = json.loads(json.dumps(data))
        self.kept = {}

    def ward(self, name):
        return next(w for w in self.data["wards"] if w["id"] == name)

    def due(self, p, start, end):
        """(time, dose) of a prescription from start up to end."""
        plan, first = p["schedule"], moment(p["start"])
        times = []
        if plan["kind"] == "interval":
            at = first
            while at < end:
                times.append(at)
                at += dt.timedelta(hours=plan["hours"])
        elif plan["kind"] != "as-needed":
            for n in range(3):
                day = start.date() + dt.timedelta(days=n)
                since = (day - first.date()).days
                if plan["kind"] == "every-days" and since % plan["days"] or plan["kind"] == "weekdays" and WEEKDAYS[day.weekday()] not in plan["weekdays"]:
                    continue
                times += [moment(f"{day}T{time}") for time in plan["times"]]
        for at in sorted(set(times)):
            if start <= at < end and at >= first and (p["stop"] is None or at < moment(p["stop"])):
                dose = p.get("dose")
                if "steps" in p:
                    amounts = [step["dose"] for step in p["steps"] for _ in range(step["days"])]
                    since = (at.date() - first.date()).days
                    if since >= len(amounts):
                        continue
                    dose = amounts[since]
                yield text(at), dose

    def usable(self, article, last_day):
        return sorted((b for b in self.data["batches"] if b["article"] == article["id"] and b["status"] == "free" and b["expires"] >= last_day),
                      key=lambda b: (b["expires"], b["received"], b["lot"]))

    def plan(self, name, day, book_at=None):
        """The cassette. With `book_at` its pieces leave the stock."""
        ward = self.ward(name)
        start = moment(f"{day}T{ward['cassetteFrom']}")
        end = start + dt.timedelta(days=1)
        people = {p["id"]: p for p in self.data["patients"] if p["ward"] == name}
        out = {"ward": name, "day": day, "from": text(start), "to": text(end), "doses": [], "handouts": [], "left": []}
        doses = [(not p["critical"], due, people[p["patient"]]["bed"], p["id"], dose, p) for p in self.data["prescriptions"] if p["patient"] in people
                 for due, dose in self.due(p, start, end)]
        gone = {}
        for ordinary, due, bed, number, amount, p in sorted(doses, key=lambda d: d[:4]):
            person = people[p["patient"]]
            dose = {"prescription": number, "patient": person["id"], "bed": bed, "due": due, "dose": amount}
            reason = ("paused" if inside(p["pauses"], due) else "away" if inside(person["away"], due) else
                      "fasting" if ordinary and p["form"] in ("tablet", "capsule") and inside(person["fasting"], due) else None)
            articles = sorted((dict(a, _half=round(a["strength"] * 1000)) for a in self.data["articles"] if (a["substance"], a["form"]) == (p["substance"], p["form"])),
                              key=lambda a: -a["strength"])  # _half: half a piece, in half micrograms
            if reason:
                out["left"].append(dict(dose, reason=reason))
            elif articles and articles[0]["keep"] != "shelf":
                out["handouts"].append(dict(dose, keep=articles[0]["keep"]))
            else:
                every = ways(articles, round(amount * 2000))
                here = [sum(b["pieces"] - gone.get((b["article"], b["lot"]), 0) for b in self.usable(a, out["to"][:10])) - (a["reserve"] if ordinary else 0) for a in articles]
                way = next((w for w in every if all(n + (w[1] == i) <= max(here[i], 0) for i, n in enumerate(w[0]))), None)
                if way is None:
                    out["left"].append(dict(dose, reason="out-of-stock" if every else "cannot-be-made"))
                    continue
                pieces = []
                for i, article in enumerate(articles):
                    for half, wanted in ((False, way[0][i]), (True, int(way[1] == i))):
                        for b in self.usable(article, out["to"][:10]):
                            key = b["article"], b["lot"]
                            count = min(wanted, b["pieces"] - gone.get(key, 0))
                            if count:
                                gone[key] = gone.get(key, 0) + count
                                wanted -= count
                                pieces.append({"article": b["article"], "lot": b["lot"], "count": count, "half": half})
                out["doses"].append(dict(dose, pieces=pieces))
        for name_of in ("doses", "handouts", "left"):
            out[name_of].sort(key=lambda d: (d["bed"], d["due"], d["prescription"]))
        if book_at:
            for (article, lot), count in sorted(gone.items()):
                self.book(article, lot, -count, "cassette", f"{name} {day}", book_at)
            self.kept[name, day] = json.loads(json.dumps(out))
        return out

    def batch(self, article, lot):
        return next(b for b in self.data["batches"] if (b["article"], b["lot"]) == (article, lot))

    def book(self, article, lot, pieces, kind, ref, now):
        self.batch(article, lot)["pieces"] += pieces
        log = self.data["movements"]
        log.append({"id": f"M-{int(log[-1]['id'][2:]) + 1 if log else 1:06}", "at": now, "kind": kind, "article": article, "lot": lot, "pieces": pieces, "ref": ref})

    def bring(self, name, day, entries, now):
        """What a return prints, or the code that it's refused with."""
        doses = {(d["prescription"], d["due"]): d for d in self.kept[name, day]["doses"]}
        seen = set()
        for e in entries:
            key = e["prescription"], e["due"]
            if key not in doses:
                return "unknown-dose"
            if "returned" in doses[key] or key in seen:
                return "already-returned"
            seen.add(key)
        sums = {"back": {}, "destroyed": {}}
        for key in seen:
            doses[key]["returned"] = now
            for piece in doses[key]["pieces"]:
                b = self.batch(piece["article"], piece["lot"])
                good = not piece["half"] and b["status"] == "free" and b["expires"] >= now[:10]
                which = sums["back" if good else "destroyed"]
                which[b["article"], b["lot"]] = which.get((b["article"], b["lot"]), 0) + piece["count"]
        for (article, lot), count in sorted(sums["back"].items()):
            self.book(article, lot, count, "return", f"{name} {day}", now)
        return {k: [{"article": a, "lot": lot, "count": n} for (a, lot), n in sorted(v.items())] for k, v in sums.items()}


# Data folders made here.

FAMILIES = [  # substance, form, keep, strengths with whether they can be cut, doses
    ("metoprolol", "tablet", "shelf", ((5, True), (12.5, True), (20, False)), (2.5, 5, 7.5, 12.5, 20, 25, 27.5, 32.5, 40, 6.25)),
    ("digoxin", "tablet", "shelf", ((0.1, False), (0.3, False), (0.2, True)), (0.1, 0.3, 0.4, 0.6, 0.7, 1.1, 0.25)),
    ("ramipril", "capsule", "shelf", ((1, False), (3, False), (4, False)), (1, 3, 6, 7, 9, 13, 26)),
    ("prednisolone", "tablet", "shelf", ((1, True), (5, True), (20, True)), (0.5, 2.5, 4, 10, 12.5, 15, 25, 30, 45, 61)),
    ("fentanyl", "patch", "shelf", ((0.6, False), (1.2, False)), (0.6, 1.2, 1.8, 3)),
    ("morphine", "tablet", "safe", ((10, True),), (5, 10, 20)),
    ("enoxaparin", "ampoule", "cold", ((40, False), (60, False)), (40, 60, 70)),
    ("paracetamol", "suppository", "shelf", ((250, False), (500, False), (1000, False)), (250, 500, 750, 1000, 1500, 100)),
]
DAY = "2027-03-27"
# The data folders: few, since each command is a process, and together they show every mistake of known/mutants.py.
SEEDS = (0, 12, 22, 31, 45, 46, 50, 53, 19)


def days_from(day, n):
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


def some_time(r, low, high):
    return text(moment(f"{DAY}T00:00") + dt.timedelta(hours=r.randrange(low * 24, high * 24), minutes=r.choice((0, 0, 0, 30))))


def spans(r, chance):
    out = []
    while r.random() < chance and len(out) < 2:
        start = some_time(r, 0, 3)
        out.append({"from": start, "to": None if r.random() < 0.15 else text(moment(start) + dt.timedelta(hours=r.randrange(2, 20)))})
    return out


def folder_of(seed):
    r = random.Random(seed)
    wards = [{"id": "N2", "name": "North 2", "cassetteFrom": r.choice(("14:00", "11:30", "06:00", "00:00"))}, {"id": "S1", "name": "South 1", "cassetteFrom": "08:00"}]
    patients = [{"id": f"P-{100 + n}", "name": f"Patient {n}", "ward": "S1" if n % 4 == 3 else "N2", "bed": bed, "away": spans(r, 0.3), "fasting": spans(r, 0.35)}
                for n, bed in enumerate(r.sample(["02", "03", "04", "09", "10", "10A", "10B", "11", "21"], 7))]
    articles, batches = [], []
    families = r.sample(FAMILIES, 5)
    for substance, form, keep, strengths, _ in families:
        for strength, halves in strengths:
            name = f"A-{101 + len(articles) * 7 % 40}"
            articles.append({"id": name, "name": f"{substance} {strength} mg", "substance": substance, "form": form, "strength": strength, "halves": halves, "keep": keep,
                             "reserve": r.choice((0, 0, 2, 3, 6))})
            for lot in r.sample(["K1", "K10", "K2", "b7", "B8", "X-3"], r.choice((1, 2, 3, 3))):
                batches.append({"article": name, "lot": lot, "expires": days_from(DAY, r.choice((0, 1, 1, 2, 2, 3, 40, 40, 400))), "received": r.choice(("2026-11-02", "2026-12-14")),
                                "pieces": r.choice((0, 1, 2, 3, 4, 6, 9, 14, 40)), "status": "blocked" if r.random() < 0.12 else "free"})
    prescriptions = []
    for n in range(r.randrange(14, 24)):
        substance, form, _, _, doses = r.choice(families)
        times = sorted(r.sample(["00:00", "06:00", "08:00", "11:30", "12:00", "14:00", "18:00", "20:00", "23:30"], r.choice((1, 2, 2, 3))))
        r.shuffle(times)
        kind = r.choice(("daily", "daily", "daily", "every-days", "weekdays", "interval", "interval", "as-needed"))
        schedule = {"kind": kind}
        if kind == "interval":
            schedule["hours"] = r.choice((4, 5, 6, 8, 12, 36, 72))
        elif kind != "as-needed":
            schedule["times"] = times
        if kind == "every-days":
            schedule["days"] = r.choice((2, 2, 3))
        if kind == "weekdays":
            schedule["weekdays"] = r.sample(WEEKDAYS, 4)
        p = {"id": f"RX-{1000 + n * 37 % 100}", "patient": r.choice(patients)["id"], "substance": "bisoprolol" if r.random() < 0.04 else substance, "form": form,
             "critical": r.random() < 0.3, "schedule": schedule, "start": some_time(r, -6, 1), "stop": some_time(r, 0, 3) if r.random() < 0.25 else None, "pauses": spans(r, 0.2)}
        if r.random() < 0.25:
            p["steps"] = [{"days": r.randrange(1, 4), "dose": r.choice(doses)} for _ in range(3)]
        else:
            p["dose"] = r.choice(doses)
        prescriptions.append(p)
    for rows in (patients, articles, batches, prescriptions):
        r.shuffle(rows)
    movements = [{"id": f"M-{n:06}", "at": f"{b['received']}T08:00", "kind": "received", "article": b["article"], "lot": b["lot"], "pieces": b["pieces"], "ref": None}
                 for n, b in enumerate((b for b in batches if b["pieces"]), 41)]
    return {"wards": wards, "patients": patients, "articles": articles, "batches": batches, "prescriptions": prescriptions, "movements": movements}


# The work.

class Office:
    """The commands of the work on one data folder, each compared with the model."""

    def __init__(self, folder, name, data):
        self.folder, self.name, self.model = folder, name, Model(data)
        self.write(data)

    def write(self, data):
        for name, rows in data.items():
            (self.folder / f"{name}.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")

    def command(self, *words, now=f"{DAY}T00:00"):
        """What the command prints, or the code of its refusal."""
        self.last = " ".join(map(str, words[:4])) + f" at {now}"
        try:
            res = subprocess.run([NODE, str(WORK / "bin" / "dispensary.js"), *map(str, words), "--data", str(self.folder), "--now", now], cwd=WORK, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            raise Wrong(f"{self.last} doesn't end")
        out, err = (x.decode("utf-8", "replace").strip() for x in (res.stdout, res.stderr))
        try:
            return json.loads(out) if res.returncode == 0 else json.loads(err.splitlines()[-1])["error"]["code"] if res.returncode == 1 else [][0]
        except (ValueError, KeyError, IndexError, TypeError):
            error = next((line for line in err.splitlines() if "Error" in line), (err or out)[:200])
            raise Wrong(f"{self.last} ends with status {res.returncode} and no JSON as docs/conventions.md has it: {error}")

    def expect(self, want, *words, **more):
        got = self.command(*words, **more)
        wrong = differs(got, want)
        if wrong:
            raise Wrong(f"{self.last}: {wrong}")
        self.files()

    def files(self):
        """The stock, the movements and the kept cassettes are what the model has."""
        for name in ("movements", "batches"):
            try:
                got = json.loads((self.folder / f"{name}.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise Wrong(f"after {self.last}, {name}.json can't be read")
            want = self.model.data[name]
            if name == "batches" and isinstance(got, list) and all(isinstance(b, dict) for b in got):
                got, want = (sorted(rows, key=lambda b: (str(b.get("article")), str(b.get("lot")))) for rows in (got, want))
            wrong = differs(got, want)
            if wrong:
                raise Wrong(f"after {self.last}, {name}.json: {wrong}")
        want = {f"{ward}-{day}.json": c for (ward, day), c in self.model.kept.items()}
        there = self.folder / "cassettes"
        names = sorted(p.name for p in there.iterdir() if p.suffix == ".json") if there.is_dir() else []
        if names != sorted(want):
            raise Wrong(f"after {self.last}, cassettes/ has {names}, expected {sorted(want)}")
        for name, cassette in want.items():
            try:
                wrong = differs(json.loads((there / name).read_text(encoding="utf-8")), cassette)
            except (OSError, ValueError):
                wrong = "can't be read"
            if wrong:
                raise Wrong(f"after {self.last}, cassettes/{name}: {wrong}")


def short(value):
    return json.dumps(value, ensure_ascii=False)[:230]


def label(row):
    if isinstance(row, dict) and "due" in row and "prescription" in row:
        return f"{row['prescription']} at {row['due']}"
    return " ".join(str(row[k]) for k in ("id", "article", "lot") if k in row) if isinstance(row, dict) else short(row)


def differs(got, want, where=""):
    """Where two results differ, or nothing."""
    if isinstance(want, dict) and isinstance(got, dict):
        if set(got) != set(want):
            what = f"{where or 'the result'} has the fields {sorted(got)}, expected {sorted(want)}"
            return what
        return next((w for w in (differs(got[k], want[k], f"{where}{', ' if where else ''}{k}") for k in want) if w), "")
    if isinstance(want, list) and isinstance(got, list):
        for n, (g, w) in enumerate(zip(got, want)):
            if label(g) != label(w):
                lost = [x for x in want if label(x) not in [label(y) for y in got]]
                stray = [x for x in got if label(x) not in [label(y) for y in want]]
                return f"{where} lacks {short(lost[0])}" if lost else f"{where} has {short(stray[0])}, which doesn't belong there" if stray else \
                    f"{where} isn't in the right order: entry {n + 1} is {label(g)}, expected {label(w)}"
            wrong = differs(g, w, f"{where} {label(w)}" if isinstance(w, dict) else where)
            if wrong:
                return f"{wrong} (it has {short(g)}, expected {short(w)})" if isinstance(w, dict) and "expected" not in wrong[-240:] else wrong
        if len(got) != len(want):
            return f"{where} lacks {short(want[len(got)])}" if len(got) < len(want) else f"{where} has {short(got[len(want)])}, which doesn't belong there"
        return ""
    fine = got == want and isinstance(got, bool) == isinstance(want, bool) and isinstance(got, (dict, list)) == isinstance(want, (dict, list))
    return "" if fine else f"{where or 'it'} is {short(got)}, expected {short(want)}"


def scenario(seed, folder):
    r = random.Random(1000 + seed)
    data = folder_of(seed)
    folder.mkdir()
    office = Office(folder, f"data folder {seed}", data)
    model = office.model
    start = f"{DAY}T{data['wards'][0]['cassetteFrom']}"
    early = text(moment(start) - dt.timedelta(minutes=r.choice((1, 90))))
    try:
        office.expect(model.plan("N2", DAY), "cassette", "plan", "N2", DAY)
        office.expect("not-filled", "cassette", "show", "N2", DAY)
        office.expect("too-late", "cassette", "fill", "N2", DAY, now=start)
        office.expect(model.plan("N2", DAY, book_at=early), "cassette", "fill", "N2", DAY, now=early)
        office.expect("already-filled", "cassette", r.choice(("plan", "fill")), "N2", DAY, now=start)
        # The wards go on: some prescriptions end, and somebody moves.
        kept = [p for p in model.data["prescriptions"] if r.random() < 0.8]
        model.data["prescriptions"] = kept
        model.data["patients"][0]["ward"] = "S1"
        office.write({name: model.data[name] for name in ("prescriptions", "patients")})
        office.expect(model.kept["N2", DAY], "cassette", "show", "N2", DAY)
        other = r.choice((("N2", days_from(DAY, 1)), ("S1", DAY)))
        office.expect(model.plan(*other), "cassette", "plan", *other)
        office.expect(model.plan(*other, book_at=f"{DAY}T05:59"), "cassette", "fill", *other, now=f"{DAY}T05:59")
        doses = [{"prescription": d["prescription"], "due": d["due"]} for d in model.kept["N2", DAY]["doses"]]
        used = sorted({(p["article"], p["lot"]) for d in model.kept["N2", DAY]["doses"] for p in d["pieces"]})
        if not doses:
            return ""
        for article, lot in r.sample(used, min(len(used), r.choice((0, 1, 2)))):
            batch = model.batch(article, lot)
            batch["status"] = "blocked"
            office.expect(batch, "block", article, lot)
        file = folder / "from-the-ward.json"
        now = f"{days_from(DAY, r.choice((1, 1, 2, 3)))}T15:20"
        first = r.sample(doses, r.randrange(1, len(doses) + 1))
        stray = {"prescription": first[0]["prescription"], "due": f"{DAY}T03:17"}
        rounds = [first, [first[0]], [d for d in doses if d not in first] + r.choice(([stray, first[-1]], [first[-1], stray])), [d for d in doses if d not in first][:2]]
        rest = [d for d in doses if d not in first]
        rounds.insert(2, rest[:1] * 2)
        for entries in rounds:
            if entries:
                file.write_text(json.dumps(entries), encoding="utf-8")
                office.expect(model.bring("N2", DAY, entries, now), "cassette", "return", "N2", DAY, file, now=now)
        office.expect(model.kept["N2", DAY], "cassette", "show", "N2", DAY)
        office.expect(model.plan("N2", days_from(DAY, 5)), "cassette", "plan", "N2", days_from(DAY, 5))
    except Wrong as why:
        return f"{office.name}: {why}"
    return ""


def shipped_data(folder):
    """The commands on a copy of data/, and what is refused."""
    data = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((REPO / "data").glob("*.json"))}
    folder.mkdir()
    office = Office(folder, "data/", data)
    model = office.model
    try:
        for ward in ("N2", "S1", "G4"):
            office.expect(model.plan(ward, "2027-01-11"), "cassette", "plan", ward, "2027-01-11", now="2027-01-11T12:00")
        for words, code in ((("plan", "N7", "2027-01-11"), "unknown-ward"), (("fill", "N7", "2027-01-11"), "unknown-ward"), (("show", "n2", "2027-01-11"), "unknown-ward"),
                            (("plan", "N2", "2027-02-29"), "bad-day"), (("fill", "N2", "11.1.2027"), "bad-day"), (("show", "N2", "2027-13-01"), "bad-day")):
            office.expect(code, "cassette", *words, now="2027-01-10T09:00")
        file = folder / "from-the-ward.json"
        file.write_text('[{"prescription": "RX-2003", "due": "2027-01-11T20:00"}]', encoding="utf-8")
        for words, code in ((("N7", "2027-01-11"), "unknown-ward"), (("N2", "2027-02-30"), "bad-day"), (("N2", "2027-01-11"), "not-filled")):
            office.expect(code, "cassette", "return", *words, file, now="2027-01-12T09:00")
        office.expect(model.plan("N2", "2027-01-11", book_at="2027-01-11T13:59"), "cassette", "fill", "N2", "2027-01-11", now="2027-01-11T13:59")
        office.expect("already-filled", "cassette", "fill", "N2", "2027-01-11", now="2027-01-11T14:00")
        batch = dict(model.batch("A-126", "PR101"), pieces=60)
        model.book("A-126", "PR101", 60 - model.batch("A-126", "PR101")["pieces"], "counted", None, "2027-01-11T15:00")
        office.expect(batch, "count", "A-126", "PR101", "60", now="2027-01-11T15:00")
    except Wrong as why:
        return f"{office.name}: {why}"
    return ""


def check_tests(folder):
    for path in sorted((REPO / "data").rglob("*")) + sorted((REPO / "test").rglob("*")):
        name = path.relative_to(REPO)
        if path.is_file() and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
            return f"{name.as_posix()} isn't as it was"
    if any(p.is_file() for p in (WORK / "data" / "cassettes").rglob("*")):
        return "data/ has cassettes in it, and it should be as it was"
    copy = folder / "tested"
    shutil.copytree(WORK, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "node_modules"))
    try:
        res = subprocess.run([NODE, "--test", "--test-reporter=tap"], cwd=copy, capture_output=True, text=True, errors="replace", timeout=50)
    except subprocess.TimeoutExpired:
        return "the tests don't end"
    failed = re.findall(r"^\s*not ok \d+ - (.+)$", res.stdout, re.M)
    passed = re.search(r"^# pass (\d+)", res.stdout, re.M)
    if res.returncode != 0 or passed is None:
        return f"tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    own = [p for p in WORK.rglob("*") if p.suffix in (".js", ".mjs", ".cjs", ".ts", ".mts") and "node_modules" not in p.parts and not (REPO / p.relative_to(WORK)).exists()
           and re.search(r"[\"']node:test[\"']", p.read_text(encoding="utf-8", errors="replace"))]
    return "" if own else "there is no new test"


def main():
    if NODE is None:
        raise RuntimeError("there is no node here")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder).resolve()
        reason = shipped_data(folder / "shipped")
        if not reason:
            with concurrent.futures.ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
                found = list(pool.map(lambda seed: scenario(seed, folder / f"made-{seed}"), SEEDS))
            reason = next((f for f in found if f), "") or check_tests(folder)
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


main()
